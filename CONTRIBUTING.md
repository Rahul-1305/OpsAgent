# Contributing

Use Python 3.12 in a virtual environment. Keep application state and secrets out of Git. Run `python -m unittest discover -v`, `python smoke.py`, `python evaluate.py` and `node --check dashboard.js`. Include a test for any changed policy or state transition. New tools must be explicitly allowlisted, read-only and bounded. Do not connect real production systems. Use synthetic fixtures and document unverified external model or container behavior.
