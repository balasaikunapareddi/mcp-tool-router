# MCP Tool Router

**My AI had 100 tools. It couldn't pick the right one.**

You connect a few MCP servers — calendar, email, payments, support, code —
and suddenly your agent has 100 tools. The usual fix is to hand the model
all 100 schemas on every request and hope. It pays for ~8,500 schema
tokens every time, and it still confuses near-siblings: refunding a
settled payment vs voiding an unsettled authorization, drafting an email
vs sending one, merging contacts vs merging tickets.

This repo is complete, runnable **routing middleware** that fixes that:
register your MCP tools once, and per request it retrieves the few tools
that match — lexical search for exact terms (SLA, PTO, T-881), live
semantic embeddings for paraphrases — then **binds only those schemas**
for the model to choose from. When the top candidates are too close to
call, it widens the set instead of guessing. Pure Python, zero required
dependencies.

![Bind all 100 tools vs route, then bind 5](assets/concept.png)

## Quickstart (one command, no API key)

```bash
git clone https://github.com/balasaikunapareddi/mcp-tool-router
cd mcp-tool-router
python3 examples/demo.py            # prompt + routing stages + cache
python3 examples/ui.py              # UI: watch 100 tools narrow to the bound set
python3 examples/build_your_app.py  # register YOUR MCP tools and route
python3 -m unittest discover -s tests -v
```

**Test it yourself in the UI** — open http://127.0.0.1:8766 after
`python3 examples/ui.py`. Type a request and watch the 100-tool grid
narrow stage by stage: lexical top-15, semantic top-15, then the hybrid
bound set, with schema tokens saved, routing latency, whether the
ambiguity fallback expanded the set, the benchmark table, and the exact
system prompt shown on the page.

![UI: 100 tools narrowing to the bound set](assets/ui-screenshot.png)

**Live model** (real embeddings + real selection, nothing mocked):

```bash
GEMINI_API_KEY=... python3 examples/demo.py live        # live selection per request
GEMINI_API_KEY=... python3 examples/demo.py benchmark   # full 100x60 benchmark
GEMINI_API_KEY=... python3 examples/ui.py               # UI with live embeddings + model
```

Models: selection `gemini-3.5-flash-lite` (override with
`MCP_ROUTER_MODEL`), embeddings `gemini-embedding-001` (override with
`MCP_ROUTER_EMBED_MODEL`). Without a key, routing still runs fully
offline and the semantic index is honestly labelled `offline-tfidf` —
it never pretends to be a live embedding model, and live selection
refuses rather than faking a pick.

## First, the context (plain English)

**MCP** (Model Context Protocol) is how AI apps plug into external
tools: each server lists its tools (`tools/list`) with a name,
description, and input schema, and the model picks one to call.

| Approach | What the model sees | Where it breaks |
|---|---|---|
| **Bind all tools** | Every schema, every request (~8,520 tokens here) | Cost and latency scale with your catalog; near-sibling tools confuse the pick |
| **Static domain toolsets** | One hard-coded domain (10 tools) | A domain classifier (or the user) must guess right first; cross-domain requests lose the gold tool entirely |
| **Semantic top-k** | The k tools whose descriptions are most similar in meaning | Exact terms, acronyms and identifiers can rank below paraphrase neighbours |
| **Hybrid + fallback (this repo)** | Lexical + semantic fused top-5; top-10 when ambiguous | Adds an embedding index to maintain; pointless if you only have a handful of tools |

Think of it as a good receptionist: instead of handing the visitor a
100-entry directory, they ask what you need and walk you to the right
five desks — and if your request could mean two things, they show you
ten desks rather than guessing wrong.

![Architecture](assets/architecture.png)

## Build an application on top of it

Register the exact payload an MCP server returns from `tools/list`:

```python
from mcp_tool_router import ToolRegistry, ToolRouter, GeminiSelector

registry = ToolRegistry()
registry.register_mcp_tools(my_mcp_tools_list, domain="mine")   # tools/list payload
router = ToolRouter(registry)                                    # indexes schemas once

route = router.route("Refund $49 to customer C-102 for the duplicate charge")
print(route.bound_names)      # ~5 tools, not 100
print(route.schema_tokens)    # tokens the model will actually pay for schemas
print(route.expanded)         # True if ambiguity widened the set to 10

call = GeminiSelector().select(route)   # live model picks ONE bound tool
print(call.tool, call.arguments, call.valid)   # validated vs bound set + schema
# Dispatch call.tool / call.arguments through your MCP client here.
```

Or use the agent wrapper with your own dispatch handlers:

```python
from mcp_tool_router import ToolRoutingAgent, demo_tools, ToolRegistry

agent = ToolRoutingAgent(ToolRegistry(demo_tools()),
                         handlers={"payments_refund_payment": my_mcp_call})
result = agent.handle("Refund $49 to customer C-102 for the duplicate charge")
print(result.call.tool, result.call.arguments, result.output)
```

Install as a library with `pip install .`. Full runnable versions:
[`examples/build_your_app.py`](examples/build_your_app.py),
[`examples/demo.py`](examples/demo.py), [`examples/ui.py`](examples/ui.py).
CLI: `mcp-tool-router route "..." [--strategy hybrid] [--select]`,
`mcp-tool-router benchmark [--offline]`, `mcp-tool-router ui`,
`mcp-tool-router prompt`.

## How routing works

1. **Registry + schema indexing** — every tool's name, domain,
   description, tags and argument names are indexed once at startup.
   Duplicate names and description-less tools are rejected: an
   undescribed tool is unroutable.
2. **Lexical retrieval** — TF-IDF cosine (pure stdlib). Catches exact
   terms embeddings blur: `SLA`, `PTO`, ticket ids, file names.
3. **Semantic retrieval** — live `gemini-embedding-001` embeddings of
   the same index text (tool embeddings computed once, query embeddings
   cached; optional on-disk cache via `MCP_ROUTER_EMBED_CACHE`).
   Offline, a TF-IDF cosine stands in and is labelled as such.
4. **Hybrid fusion** — weighted reciprocal-rank fusion of both rankings.
5. **Ambiguity fallback expansion** — if the top two fused scores are
   within a margin, the retrievers disagree on #1, or every score is
   weak, the bound set expands from top-5 to top-10. Widening costs a
   few hundred tokens; guessing wrong costs the whole task.
6. **Dynamic binding** — only the bound schemas are put in the prompt.
   The model must choose one of them; invented tools and arguments
   that fail the chosen schema are rejected deterministically.
7. **Caching** — route results are cached by (strategy, request);
   repeat requests return in microseconds, labelled as cache hits.

## Fair benchmark — real numbers, same model for every arm

100 tools across 10 domains (calendar, email, files, payments, CRM,
support, travel, code, data, HR), 60 labelled requests with a gold tool
and expected arguments. Several tools are deliberate near-siblings
(refund/void/dispute, draft/send/reply, merge contacts/merge tickets),
because real catalogs look like that.

Every arm gets the **same requests, same selection prompt, same live
model** (`gemini-3.5-flash-lite`, temperature 0) and the same
argument-checking rule (expected substrings in the flattened argument
values, case/comma-insensitive). Only the bound set differs. Schema
tokens are estimated chars/4 with the same estimator for all arms;
prompt tokens are the real `usageMetadata` counts from the API.
Query embeddings are computed once and shared across arms, as they
would be behind one index; routing latency therefore excludes the
one-time index build. Reproduce:
`GEMINI_API_KEY=... python3 examples/demo.py benchmark`
(raw per-request detail in [`benchmarks/results.json`](benchmarks/results.json)).

| Strategy | Correct tool (live) | Correct args | Gold recall in bound set | Mean bound | Schema tokens | Prompt tokens (API) | Mean latency |
|---|---|---|---|---|---|---|---|
| All 100 tools bound | 60/60 | 60/60 | 60/60 | 100 | 8,520 | 14,495 | 1,169 ms total |
| Static domain (10) | 52/60 | 52/60 | 52/60 | 10 | 855 | 1,730 | 984 ms total |
| Semantic top-5 | not measured* | — | **60/60** | 5 | 444 | — | 11 ms routing |
| Hybrid + fallback | not measured* | — | **60/60** | 6.75 | 603 | — | 11 ms routing |

What the numbers say:

- **Binding all 100 tools is accurate here — and ruinously expensive.**
  The live model picked correctly 60/60, but paid a mean 14,495 prompt
  tokens per request (8,520 estimated schema tokens) and the slowest
  mean latency. That bill is paid on *every* request, forever, and it
  grows with every tool you add.
- **Static domain toolsets lose the tool before the model starts.**
  The domain classifier sent 8 of 60 requests to the wrong domain, so
  the gold tool was not even bound; selection capped at 52/60 no matter
  how good the model is.
- **Retrieval keeps the gold tool and drops ~93% of the schema bill.**
  Semantic top-5 and hybrid both recalled the gold tool 60/60.
  Hybrid bound a mean 6.75 tools (603 schema tokens, 14x less than
  all-tools) and its ambiguity fallback expanded the set on 21 of 60
  requests — the close calls where guessing would be the risk.
- In a separate live demo run, the model chose correctly on all four
  confusable requests shown in `examples/demo.py live` (refund vs void,
  SLA check, draft vs send) from the hybrid bound set.

\* Live selection for the semantic and hybrid arms is reported as
*not measured*, not estimated: after 154 live selections the Gemini
free-tier daily quota for `gemini-3.5-flash-lite` (500 generate-content
requests/day) was exhausted. Retrieval metrics above are complete for
all 60 requests and all four arms; the all-tools and static live arms
are complete at 60/60 each. Re-running
`GEMINI_API_KEY=... python3 examples/demo.py benchmark` after the quota
resets resumes from the local selection cache and fills in the two
missing arms — no number in this table is interpolated.

Read this honestly: this is a 100-tool demo catalog with one labelled
request set, not a production benchmark. The static-domain arm uses a
TF-IDF domain classifier — a human picking the domain would do better,
at the cost of making the user do the routing. The all-tools arm is
given the identical prompt and model; its failure here is the token
bill and latency, not accuracy on this request set — a weaker model
or a larger, messier catalog is where the accuracy cost shows up. Your catalog will differ — the harness is
in the repo so you can measure it on your own tools and requests.

## When to use it — and when not to

- ✅ 30+ tools across several MCP servers, especially with confusable
  near-siblings, and per-request token cost that matters.
- ✅ You need an auditable answer to "why did the model see these
  tools?" — every route carries per-stage rankings, margin and
  expansion reason.
- ❌ A handful of tools: bind them all; routing adds an index for
  nothing.
- ❌ Tools with poor descriptions: retrieval is only as good as the
  text you index. Fix descriptions first — the router will tell you
  (weak-score expansions are the symptom).

## Guardrails (on by default)

- **Scope lock** — the agent only selects a tool for a task request;
  off-scope asks are refused before routing.
- **Prompt-injection defense** — requests are screened for
  instruction-override language ("ignore previous instructions",
  "bind all tools"); the deciding core (routing, binding, validation)
  is deterministic code the model cannot steer.
- **Bound-set gate** — the model may only choose a dynamically bound
  tool; invented tool names are rejected.
- **Argument gate** — arguments are validated against the chosen
  tool's JSON schema (required fields, types, enums, no unknown keys)
  before anything is dispatched.
- **Honest mode labels** — `live:gemini-embedding-001` vs
  `offline-tfidf`, cache hits, and expansions are always stated.

## Repository layout

```text
src/mcp_tool_router/
  prompts.py     system prompt, separate and inspectable
  schemas.py     ToolSpec (MCP tools/list shape) / RouteResult / ToolCall
  registry.py    tool registry, MCP payload registration, domains
  retrieval.py   lexical TF-IDF + live Gemini embeddings + RRF fusion
  router.py      four strategies, ambiguity fallback, route cache
  llm.py         live Gemini selection, validated against the bound set
  guardrails.py  scope lock + injection screen + argument validation
  agent.py       ToolRoutingAgent: guardrails -> route -> select -> dispatch
  catalog.py     100 demo tools, 10 domains, 60 labelled requests
  benchmark.py   fair four-arm benchmark (live or retrieval-only)
  ui.py          animated 100 -> k narrowing UI (stdlib server)
  cli.py         route / benchmark / ui / prompt
examples/        demo.py · ui.py · build_your_app.py
tests/           15 unittest tests, no external dependencies, no key needed
benchmarks/      results.json — raw per-request benchmark detail
assets/          concept + architecture diagrams, UI screenshot
scripts/         make_diagrams.py
```

Why no framework: the registry, retrieval, fusion, fallback and
fairness contract are the point; pure stdlib keeps every number
reproducible with zero installs. The live layer talks to Gemini over
REST directly — swap `llm.py`/`retrieval.py` for your provider.

## Contributing

Issues and PRs welcome — especially harder tool catalogs where routing
loses, confusable tool pairs, and fair-baseline critiques.
Run `python3 -m unittest discover -s tests -v` before submitting.
See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE). Build on it freely; a star helps others
find it. ⭐
