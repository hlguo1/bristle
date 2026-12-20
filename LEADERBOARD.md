# `bristle` Leaderboard

All scores are produced by the frozen evaluator (`python3 -m bristle.eval --strict`) on pure Python 3.10+ stdlib under hard budgets (`train_s <= 15s`, `model_kb <= 2048 KB`, `p95_ms <= 2.0 ms`).

| Rank | Run / Model | DEV Composite | DEV F1 | DEV AUC | DEV R@3%FPR | DEV FPR | Holdout Composite | Holdout FPR | p95 Latency | Model Size |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `v0_word_nb` (baseline) | **0.5169** | 0.8876 | 0.9618 | 0.6786 | 0.1471 | 0.5993 | 0.1397 | 0.0601 ms | 69.6 KB |

## How to Submit a Better Champion
1. Fork this repo and edit **only** `bristle/classifier.py`.
2. Run `python3 -m unittest discover -s tests -v && python3 -m bristle.eval --strict`.
3. Open a PR with your `results.tsv` row. CI automatically re-runs the frozen evaluator and anti-cheat AST guard.
