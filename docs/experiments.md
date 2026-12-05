# Experiment log

Development took place on a Windows desktop with Ryzen 9 9900X, NVIDIA RTX 5060 Ti 16 GB, 32 GB RAM, and local Ollama. The benchmark figures in the first row are transcribed from the terminal screenshots shared during development; the remaining figures are from saved JSON artifacts or test logs. No real client or production data was used.

| ID | Experiment | Outcome and engineering decision |
|---|---|---|
| 000 | Local inference | Initial ambiguous thinking-mode request exhausted 4,096 context tokens (23 prompt + 4,073 generation); no final answer, 122.83 s, 68.56 t/s. More specific prompt, disabled thinking and changed limits yielded 409 output tokens, 69.59 t/s, 12.81 s. Confounded comparison, not a controlled thinking-only test. |
| 001 | Classification category definitions | V1 3/6 → V2 6/6 category accuracy. Priority regressed 6/6 → 5/6. Explicit category boundaries fixed dashboard-speed and outage mislabels. |
| 002 | Priority definitions | V3 6/6 category and priority on development cases; 12/12 category and 11/12 priority on separate validation set. Minor impressions decline labeled low rather than medium; policy ambiguity noted. |
| 003 | Deterministic KPI context | C103 report coverage 1/4 → 4/4 efficiency KPIs. Investigation 8.669 → 9.914 s, one observation each. |
| 004 | Structured review | C103 all 12 numerical fields matched, no corrective retry, 17.803 s recorded review. |
| 005 | Fault injection | Synthetic CPA of $15 rejected, one live corrective callback restored $10; 10.871 s. |
| 006 | Integration | C103 completed in 22.744 s; invalid C999 rejected before inference in 0.038 s, audit saved. |
| 007 | Local RAG | Six documents, six queries, Hit@1 5/6 and Hit@3 6/6. Three live policy questions answered with retrieved citations. |
| 008 | Hybrid policy retrieval | C103 successful (25.759 s); CHG-501 and KPI-401 added outside top-three ranking. C102 abstained despite relevant context. |
| 009 | V2 prompt change | Live C102 and C103 abstained, C101 completed. Failed optimization preserved. |
| 010 | Controlled replay | Fixed upstream artifacts, three repeats per campaign/variant, three V3 negative controls. V1 7/9, V2 3/9, V3 9/9 advisories. V2 error: unretrieved citation ID. V3 correctly abstained 3/3 on irrelevant control. |
| 011 | V3 live integration | C102 completed, C101 and C103 abstained. Fresh upstream context and stochastic generation differ from replay. |
| 012 | Deterministic fallback | Two historical V3 failures and one fresh C103 abstention recovered with narrow rules; live end-to-end 23.998 s, rule resolution 1.243 ms. |
| 013 | Restricted hardening | C103 and C101 live results independently rechecked database and suppressed model prose. Total 40.436 and 94.357 s; always human review. |

## Classification evaluation

| Artifact | Cases | Category | Priority | Schema | Scored routing | Mean latency (s) |
|---|---:|---:|---:|---:|---:|---:|
| `baseline.json` | 6 | 50% | 100% | 100% | 100% | 2.644 |
| `baseline_repeat.json` | 6 | 50% | 100% | 100% | 100% | 1.579 |
| `prompt_v2.json` | 6 | 100% | 83.33% | 100% | 100% | 1.706 |
| `prompt_v3.json` | 6 | 100% | 100% | 100% | 100% | 2.803 |
| `validation_v3.json` | 12 | 100% | 91.67% | 100% | 100% | 1.958 |

Routing accuracy excludes unlabeled cases (5/6 development and 10/12 validation). V3 validation is a separate dataset, not a large independent holdout or a statistically representative sample.

## Policy replay results

| Campaign | V1 | V2 | V3 |
|---|---:|---:|---:|
| C101 | 3/3 | 2/3 | 3/3 |
| C102 | 1/3 | 1/3 | 3/3 |
| C103 | 3/3 | 0/3 | 3/3 |
| Negative control | Not tested | Not tested | 3/3 abstentions |

Completion means a schema- and citation-checked advisory, not independently verified semantic correctness. Three repeats over three scenarios are not nine independent scenarios. The negative control is one repeated irrelevant question. Live integration showed why offline replay success should not be extrapolated to deployment.

## Software testing

The final Windows log contains 79 tests passing in 0.079 s. Independent offline regression rerun against the uploaded source: 79 passed in 0.030 s on Python 3.13.5 / Pydantic 2.13.5 (Ollama and UI packages were absent; inference tests used mocks). This does not reproduce GPU inference or interactive UI behavior. The updated console and campaign analytics pages were visually verified on Windows; the grouped accuracy chart has not been independently visually verified in its final version. The code does use unstacked grouped marks and a fixed 0–100 axis.
