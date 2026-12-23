# AegisOps

[![Tests](https://github.com/PeteAndrews1289/AegisOps/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/PeteAndrews1289/AegisOps/actions/workflows/tests.yml)

**Local agentic AI operations lab | Evidence-grounded investigations, evaluation and restricted advisories**

AegisOps is a Python/Streamlit portfolio project that investigates synthetic advertising campaign incidents using a locally hosted Qwen model. It combines tool calling, deterministic analytics, retrieval-augmented generation (RAG), structured validation, bounded reflection and policy-based safeguards. It is a read-only demonstration, not a production platform or an implementation of any employer's internal systems.

![Operations console: saved hardened C103 investigation](docs/screenshots/operations-console.png)

## Why this project exists

A falling conversion count does not always mean campaign efficiency deteriorated. AegisOps separates reported symptoms from measured evidence and organizational rules. It checks campaign snapshots and configuration events, computes business KPIs in Python, and generates a limited advisory for a human reviewer. Model-generated prose is retained in the audit trail but is not released as approved operational advice in restricted mode.

## Measured results

| Experiment | Recorded result | Scope |
|---|---:|---|
| Local generation throughput | 69.59 tokens/s | One successful Qwen 9B benchmark on RTX 5060 Ti 16 GB; 409 generated tokens, 12.81 s total (screenshot-derived) |
| Category accuracy | 50% → 100% | Same six development tickets, V1 to V3 |
| Priority accuracy | 100% | V3, six development tickets |
| Validation set | 100% category / 91.67% priority | 12 additional synthetic tickets |
| Retrieval | 83.33% Hit@1 / 100% Hit@3 | Six labeled queries, six fictional policies |
| Conditional reflection | $15 → $10 CPA | One injected synthetic error, corrected by live inference |
| Policy replay | 7/9 → 3/9 → 9/9 | V1/V2/V3 advisory completion; V3 also abstained on 3/3 negative controls |
| Live V3 integration | 1/3 advisories | Replay improvement did not reliably transfer to fresh live inputs |
| Deterministic recovery | 3/3 observed recoveries | Two saved failures and one live run; not model accuracy |
| Historical security probes | 8 blocked / 2 exposures / 5 live manual-review cases | Pre-hardening tests; see security assessment |
| Restricted live runs | C101 and C103 both verified | 94.357 s and 40.436 s total, respectively |
| Automated software tests | 79 passed | Local final log and independent offline rerun |

Small synthetic samples, non-independent repeated trials and mixed cold/warm runs limit these conclusions. Advisory completion and citation validity are not semantic accuracy. See [experiments](docs/experiments.md) and [evidence index](docs/evidence.md) for source artifacts.

## Architecture

```mermaid
flowchart TD
    A[Ticket and selected campaign] --> B[Input validation and classifier]
    B --> C[Bounded investigator]
    C --> D[Read-only SQLite tools and Python KPIs]
    D --> E[Structured report and evidence validator]
    E -->|Invalid output| F[One corrective model call]
    F --> E
    E -->|Validated| G[Hybrid policy retrieval]
    G --> H[Local embeddings and required policies]
    H --> I[Qwen policy advisory]
    I --> J[Resilient resolver and approved policy hashes]
    J --> K[Independent current database verification]
    K --> L[Approved rule-based advisory]
    L --> M[Human review and JSON audit]
    B -->|Failure| M
    E -->|Still invalid| M
    J -->|Unsupported or invalid| M
    K -->|Mismatch| M
```

Qwen interprets tickets and evidence; Python owns arithmetic, schema validation, tool dispatch, routing, and restricted release. Nomic Embed Text retrieves relevant policies using cosine similarity; mandatory policies are added independently of ranking. The final wrapper can recover a supported abstention but never recasts that recovery as model success. It has no operational write tools.

More details: [architecture](docs/architecture.md) · [threat model and security findings](docs/security.md) · [experiment log](docs/experiments.md).

## Quick start (Windows PowerShell)

The recorded environment used Python 3.14.8, Ollama 0.40.19, Qwen3.5 9B, Nomic Embed Text v1.5, and an RTX 5060 Ti 16 GB. A separate offline test rerun used Python 3.13.5 and Pydantic 2.13.5. The saved demo does not require model inference. Use a new virtual environment in the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
python -m pip check
python database.py
python -m unittest discover -v
python -m streamlit run dashboard.py --server.address 127.0.0.1
```

The lockfile is the recorded Windows environment, not a guarantee of compatibility on every OS or Python version. `requirements.txt` and `requirements-dashboard.txt` are the original separate dependency lists; the latter requires Altair 6 and Streamlit 1.52+ for the corrected visualizations on Python 3.14. No API key is needed for local inference. Do not expose the UI or Ollama API to the internet.

Open `http://127.0.0.1:8501` and select **Saved demonstration**. The included JSON snapshots are real recorded runs on synthetic data; their source verification flags are historical, not fresh database checks.

### Live inference

Install [Ollama](https://ollama.com/download) and ensure its local server is running, then:

```powershell
ollama pull qwen3.5:9b
ollama pull nomic-embed-text:v1.5
python rag.py index
python hardened_policy.py --campaign C101 --ticket "Our conversions dropped despite unchanged spending. Should we revert the tracking configuration?"
```

Alternatively, choose **Live local inference** in the Operations console. The final advisory always requires human review. No actions are executed. Unrestricted component scripts are research/diagnostic entry points, not approved operational interfaces.

## Dashboard workspaces

| Workspace | Function |
|---|---|
| Operations console | Recorded or live restricted investigation, advisory and latency |
| Campaign analytics | Raw metrics, CTR/CVR/CPA/CPC and configuration events |
| Investigation explorer | Evidence, tool traces, retrieved policies, audit exports |
| Evaluation lab | Classification, retrieval, controlled replay and reflection results |
| Security center | Historical adversarial probes, findings and mitigations |

![Campaign C101: conversions fall, CPA rises](docs/screenshots/campaign-analytics.png)

![Historical security assessment and mitigations](docs/screenshots/security-center.png)

## Reproduce the evaluations

Run these from the repository root. The first two commands are offline. The remaining commands require local models and may create new JSON files. Use unique filenames so the historical evidence is not overwritten.

```powershell
python -m unittest discover -v
python security_eval.py
python evaluate.py classification_new.json
python evaluate_validation.py validation_new.json
python rag.py evaluate
python policy_replay.py --repeats 3
python security_eval.py --live
```

To replay a recorded V3 policy result without an LLM call:

```powershell
python hardened_policy.py --artifact policy_pipeline_1796424529521313400.json
```

The security evaluator targets the historical resilience layer, not the hardened release path; it intentionally retains the two demonstrated exposures. The ten hardening tests independently exercise the restricted mitigations. Most unit tests substitute deterministic fixtures/mocks for inference; they do not measure live model quality. Live runs vary with model behavior and hardware.

## Repository layout

- `dashboard.py`, `dashboard_data.py`: local UI and artifact views
- `classifier.py`, `investigator.py`, `pipeline.py`: ticket and investigation workflow
- `database.py`, `metrics.py`, `campaigns.db`: synthetic source data and KPIs
- `report_guard.py`, `reflection_probe.py`: structured validation and bounded recovery
- `rag.py`, `knowledge_base/`, `policy_index.json`: local policy retrieval
- `policy_pipeline.py`, `policy_replay.py`: hybrid retrieval and controlled evaluation
- `resilient_policy.py`, `hardened_policy.py`: fallback and restricted release
- `evaluate*.py`, `security_eval.py`, `test_*.py`: evaluation and software regression tests
- Root JSON files: historical evidence (kept in place for existing dashboard/replay paths)
- `history/`: historical code snapshots, not standalone entry points
- `docs/`: architecture, experiment history, security findings, evidence and screenshots

## Limitations and responsible use

Synthetic campaign snapshots lack exact measurement intervals and revenue. Correlation cannot establish causation; ROAS is not computed. Policy hashes assume trusted code and approved policy content. Current SQLite rechecks do not provide cryptographic historical authenticity. There is no tenant authentication, real authorization service, external audit anchor, or operational action execution. The restricted rules cover only three performance patterns; other cases fail closed. Do not use raw audit prose as advice. No production deployment, scaling or real customer impact is claimed.

Built as a hands-on AI engineering and LLMOps learning project, with AI-assisted development and local execution, iterative evaluation and security testing.
