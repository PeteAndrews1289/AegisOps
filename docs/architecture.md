# Architecture and implementation decisions

## Execution path

The supported operational entry points are `hardened_policy.py` and the localhost dashboard. The other entry points are useful for research and debugging; they must not be treated as authorized remediation systems.

| Stage | Implementation | Control |
|---|---|---|
| Intake | `pipeline.run_pipeline` | Reject empty ticket and missing campaign before inference |
| Classification | `classifier.classify_ticket` | Pydantic strict schema; finite category and priority enums |
| Route | `classifier.determine_route` | High/critical, billing or model-requested review escalate |
| Investigation | `investigator.investigate` | Two scoped read-only tools, max 5 turns and 6 tool calls, required successful evidence |
| Metrics | `database.py`, `metrics.py` | Parameterized SQLite reads, deterministic percentage changes and four KPIs; undefined ratios return null |
| Review | `report_guard.py` | Compare structured metric claims and event IDs with tool trace; one corrective attempt; no proven causation |
| Retrieval | `rag.py` | Nomic Embed Text v1.5, cosine ranking, top-three, index staleness detection |
| Policy | `policy_pipeline.py` | Add mandatory policy IDs from observed conditions; validate cited IDs; retain raw result |
| Resilience | `resilient_policy.py` | Recheck evidence, exact approved policy hashes; recover only explicitly eligible abstentions within three rules |
| Restricted release | `hardened_policy.py` | Independent current DB re-read; approved rule advice only; always human review |
| UI | `dashboard.py` | Local-only demo, separates released advice from untrusted audit prose |

## Data and model roles

The synthetic database holds three campaigns, two snapshots per campaign, and three recorded configuration events. C101 has a 40% conversion decline with unchanged spend and traffic; CPA rises from $10 to $16.6667. C102 shows slight improvement on recorded volume metrics, with no recorded events. C103 has proportional 50% declines in traffic, conversions and spend, with all four efficiency KPIs stable. Exact measurement windows are absent; configuration dates are not proof of causal timing.

Qwen3.5 9B is the local language model (Ollama). Nomic Embed Text v1.5 supplies 768-dimensional document and query embeddings in the recorded index. The six small documents are indexed as whole documents; a dedicated vector database is unnecessary for this corpus. Document/query task prefixes are distinct. Policies are fictional and versioned by text hashes. Changes require deliberate review of pinned hashes and a rebuilt index.

## Tradeoffs

- Fixed business rules are more appropriate than model guesses for hard constraints and arithmetic.
- Tool calls are selected by the model but executed by the host; both metrics and changes are required, so a direct deterministic retrieval baseline would be a sensible comparison in a larger evaluation.
- Extra context improved KPI coverage in one paired observation. It increased observed latency, not necessarily consistently.
- Reflection is conditional on validation failures; the initial structured review still requires a model call.
- Hybrid retrieval avoids relying on semantic ranking for mandatory policies.
- Model abstention is a valid state. The resolver can supply narrow predefined guidance only after eligible abstention; it does not convert arbitrary failures into success.
- Restricted mode deliberately trades breadth and automation for predictable, limited advice. It suppresses even benign model prose. Human review is a routing label, not an actual approval system.

## Performance and observability

Audits preserve stage timing, model configuration, tool results, original model output, policy IDs, rule IDs and routing. The dashboard exposes historical flags as snapshots. Cold/warm inference and model response length vary; the recorded C101 restricted run took 94.357 s and C103 took 40.436 s. These are two observations, not SLA estimates. The current source check took about 1.215 and 1.256 ms for the restricted resolution respectively; overall execution still depends on upstream inference.
