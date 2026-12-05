# AegisOps dashboard

Extract into the existing project root alongside `hardened_policy.py`, `database.py` and the JSON artifacts. Activate the existing virtual environment, install `requirements-dashboard.txt`, then launch `python -m streamlit run dashboard.py --server.address 127.0.0.1`. The included hardened artifact is the actual user-supplied live C103 audit, not simulated dashboard data.

Saved demonstration does not contact Ollama. Live mode invokes the hardened backend and saves a separate JSON artifact. Model prose is visible only in explicitly labeled audit panels; do not act on it. The saved demonstration displays recorded verification status, not a new source verification. All inputs and historical files are assumed local and trusted as files, not as instructions. Do not expose this dashboard over a network. No production authentication or operational actions are implemented. Historical security outcomes are pre-hardening and remain unchanged.

Run `python -m unittest test_dashboard_data -v` for the six helper tests. Live UI requires Streamlit and the existing project dependencies. The dashboard does not modify the database or knowledge base.
