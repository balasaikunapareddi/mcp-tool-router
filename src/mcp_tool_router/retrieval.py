"""Retrieval over tool schemas: lexical TF-IDF + live semantic embeddings.

Lexical search is pure-stdlib TF-IDF and catches exact terms, acronyms and
identifiers (SLA, PTO, T-881). Semantic search uses real Gemini embeddings
(gemini-embedding-001) when a key is configured; without a key it falls
back to a character/word TF-IDF cosine that is honestly labelled
``offline-tfidf`` — never presented as a live embedding model.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import urllib.error
import time
import urllib.request
from collections import Counter

from .schemas import ToolSpec

_TOKEN = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")
_STOP = {"the", "a", "an", "to", "of", "for", "and", "or", "my", "me", "i",
         "is", "are", "in", "on", "with", "from", "that", "this", "it",
         "do", "does", "how", "what", "when", "all", "into", "by", "at"}


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 1]


class TfidfIndex:
    """TF-IDF cosine over tool index text (name, description, tags, args)."""

    def __init__(self, tools: list[ToolSpec]):
        self.tools = tools
        docs = [Counter(tokenize(t.index_text)) for t in tools]
        df = Counter()
        for doc in docs:
            df.update(doc.keys())
        n = max(1, len(tools))
        self.idf = {w: math.log((n + 1) / (c + 1)) + 1.0 for w, c in df.items()}
        self.vectors = [self._vec(d) for d in docs]

    def _vec(self, counts: Counter) -> dict[str, float]:
        vec = {w: (1 + math.log(c)) * self.idf.get(w, 1.0) for w, c in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {w: v / norm for w, v in vec.items()}

    def search(self, query: str, k: int | None = None) -> list[tuple[ToolSpec, float]]:
        q = self._vec(Counter(tokenize(query)))
        scored = []
        for tool, vec in zip(self.tools, self.vectors):
            score = sum(w * vec.get(tok, 0.0) for tok, w in q.items())
            scored.append((tool, score))
        scored.sort(key=lambda x: -x[1])
        return scored[:k] if k else scored


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


class GeminiEmbedder:
    """Live Gemini embeddings via REST (stdlib only, nothing mocked).

    Reads GEMINI_API_KEY / GOOGLE_API_KEY from the environment. Tool
    embeddings are computed once at index time and cached in memory;
    query embeddings are cached per query string.
    """

    model = os.environ.get("MCP_ROUTER_EMBED_MODEL", "gemini-embedding-001")
    dims = 768

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        self._cache: dict[str, list[float]] = {}
        self.calls = 0
        # Optional on-disk embedding cache (index once, reuse across runs):
        # MCP_ROUTER_EMBED_CACHE=/path/to/cache.json
        self.cache_path = os.environ.get("MCP_ROUTER_EMBED_CACHE")
        if self.cache_path and os.path.exists(self.cache_path):
            try:
                with open(self.cache_path) as fh:
                    self._cache = json.load(fh)
            except (ValueError, OSError):
                self._cache = {}
        # Seconds to wait between embedding batches. Free tiers rate-limit
        # embeddings per minute; pacing avoids 429s. Set 0 on a paid key.
        self.pace_s = float(os.environ.get("MCP_ROUTER_EMBED_PACE_S", "2"))

    def _key(self, text: str, task_type: str) -> str:
        return hashlib.sha256(f"{self.model}|{task_type}|{text}".encode()).hexdigest()

    def _save_cache(self) -> None:
        if self.cache_path:
            os.makedirs(os.path.dirname(os.path.abspath(self.cache_path)), exist_ok=True)
            with open(self.cache_path, "w") as fh:
                json.dump(self._cache, fh)

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def embed(self, texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
        if not self.available:
            raise RuntimeError("no GEMINI_API_KEY configured for live embeddings")
        missing = [t for t in texts if self._key(t, task_type) not in self._cache]
        for i in range(0, len(missing), 10):
            batch = missing[i:i + 10]
            payload = {"requests": [
                {"model": f"models/{self.model}",
                 "content": {"parts": [{"text": t}]},
                 "taskType": task_type,
                 "outputDimensionality": self.dims} for t in batch]}
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.model}:batchEmbedContents",
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json",
                         "x-goog-api-key": self.api_key})
            for attempt in range(5):
                try:
                    self.calls += 1
                    with urllib.request.urlopen(req, timeout=90) as resp:
                        out = json.load(resp)
                    break
                except urllib.error.HTTPError as exc:
                    body = exc.read().decode(errors="replace")
                    # Intermittent HTML 400s from the front end are transient;
                    # a real API 400 is JSON and is not retried.
                    transient = exc.code in (429, 500, 503) or body.lstrip().startswith("<")
                    if not transient or attempt == 4:
                        raise RuntimeError(f"Gemini HTTP {exc.code}: {body[:400]}") from exc
                    time.sleep(15 * (attempt + 1))  # free-tier rate limit backoff
                except (urllib.error.URLError, ConnectionError, TimeoutError):
                    if attempt == 4:
                        raise
                    time.sleep(15 * (attempt + 1))
            time.sleep(self.pace_s)  # stay under free-tier per-minute limits
            for text, emb in zip(batch, out["embeddings"]):
                self._cache[self._key(text, task_type)] = emb["values"]
        if missing:
            self._save_cache()
        return [self._cache[self._key(t, task_type)] for t in texts]


class SemanticIndex:
    """Semantic ranking: live embeddings when keyed, labelled TF-IDF otherwise."""

    def __init__(self, tools: list[ToolSpec], embedder: GeminiEmbedder | None = None):
        self.tools = tools
        self.embedder = embedder or GeminiEmbedder()
        self.mode = "offline-tfidf"
        self._vectors: list[list[float]] | None = None
        self._tfidf = TfidfIndex(tools)
        if self.embedder.available:
            self._vectors = self.embedder.embed([t.index_text for t in tools])
            self.mode = f"live:{self.embedder.model}"

    def search(self, query: str, k: int | None = None) -> list[tuple[ToolSpec, float]]:
        if self._vectors is not None:
            qv = self.embedder.embed([query], task_type="RETRIEVAL_QUERY")[0]
            scored = [(t, cosine(qv, v)) for t, v in zip(self.tools, self._vectors)]
            scored.sort(key=lambda x: -x[1])
            return scored[:k] if k else scored
        return self._tfidf.search(query, k)


def reciprocal_rank_fusion(rankings: list[list[tuple[ToolSpec, float]]],
                           weights: list[float] | None = None,
                           rrf_k: int = 60) -> list[tuple[ToolSpec, float]]:
    """Fuse lexical + semantic rankings (weighted RRF)."""
    weights = weights or [1.0] * len(rankings)
    fused: dict[str, tuple[ToolSpec, float]] = {}
    for ranking, weight in zip(rankings, weights):
        for rank, (tool, _score) in enumerate(ranking, start=1):
            prev = fused.get(tool.name, (tool, 0.0))[1]
            fused[tool.name] = (tool, prev + weight / (rrf_k + rank))
    return sorted(fused.values(), key=lambda x: -x[1])
