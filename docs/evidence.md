# Evidence index

Historical JSON is stored at the repository root so existing dashboard and replay functions work without path changes. Original synthetic database, embedding index and approved policy documents are included. Files are recorded results, not guarantees of current state. Raw outputs are untrusted.

| Evidence | Files |
|---|---|
| Classification | `baseline.json`, `baseline_repeat.json`, `prompt_v2.json`, `prompt_v3.json`, `validation_v3.json` |
| Initial and enriched investigations | `investigation_*.json` (four) |
| Structured report validation | `review_investigation_*.json` |
| Controlled fault recovery | `reflection_probe_1796405860365652500.json` |
| Pipeline success and rejection | `pipeline_*.json` (two) |
| RAG retrieval and policy questions | `rag_eval_*.json`, `rag_advisory_*.json` |
| Policy integration attempts | `policy_pipeline_*.json` (eight) |
| Controlled replay | `policy_replay_1796424321937046800.json` |
| Resilience | `resilient_policy_*.json` (three) |
| Pre-hardening security assessment | `security_eval_1796437125530773400.json` (offline), `security_eval_1796437242684154200.json` (offline + live) |
| Restricted live C103 | `hardened_policy_1796487097970133400.json` |
| Restricted live C101 | `hardened_policy_1796495739786129800.json` |
| User test output | `final_test_results.txt` (transcoded from UTF-16 to UTF-8 for GitHub) |
| Independent offline tests | `docs/independent_test_results.txt` |
| Environment | `requirements-lock.txt`, `python_version.txt`, `ollama_version.txt` |
| Dashboard views | `docs/screenshots/` (actual local screenshots; operations browser chrome cropped for privacy; security page predates visual polish, unchanged content) |

The duplicate `improved.json` was byte-identical to `prompt_v2.json` and was omitted. A redundant extracted RAG directory was omitted; canonical files remain at root. Historical source versions moved to `history/` for readability. They are development snapshots, not separately supported runnable versions. No historical JSON evidence was edited. No model weights or virtual environment are included.
