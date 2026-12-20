# Contributing

Issues and PRs welcome — especially harder tool catalogs where routing
loses, confusable tool pairs, and fair-baseline critiques.

Run the tests before submitting (no dependencies, no API key needed):

```bash
python3 -m unittest discover -s tests -v
```

Live numbers need a Gemini key: `GEMINI_API_KEY=... python3 examples/demo.py benchmark`.
Never commit a key. Keep the deciding core (routing, binding, validation)
deterministic; the model only chooses among bound tools.
