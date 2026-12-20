# `bristle` Leaderboard

All scores are produced by the frozen evaluator (`python3 -m bristle.eval --strict`) on pure Python 3.10+ stdlib under hard budgets (`train_s <= 15s`, `model_kb <= 2048 KB`, `p95_ms <= 2.0 ms`).

| Rank | Run / Model | DEV Composite | DEV F1 | DEV AUC | DEV R@3%FPR | DEV FPR | Holdout Composite | Holdout FPR | R1 Red-Team Suite | p95 Latency | Model Size |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `e6_clean_l2_neg_cal` (Round-1) | **0.9692** | 0.9673 | 0.9862 | 0.9484 | 0.0037 | **0.9801** | 0.0110 | 30/30 (1.0000) | 1.1273 ms | 63.2 KB |
| 2 | `e4_blue_harden_r1` | 0.9673 | 0.9652 | 0.9858 | 0.9444 | 0.0037 | 0.9662 | 0.0331 | 25/30 (0.8333) | 0.7987 ms | 69.5 KB |
| 3 | `e3_unified_ctx_adagrad` | 0.9655 | 0.9610 | 0.9870 | 0.9444 | 0.0037 | 0.9642 | 0.0331 | 0/30 (0.0000)* | 0.6916 ms | 69.5 KB |
| 4 | `e2_obf_decode_struct` | 0.8950 | 0.8793 | 0.9730 | 0.8175 | 0.0294 | 0.8998 | 0.0074 | n/a | 0.6038 ms | 60.4 KB |
| 5 | `e1_nfkc_ngram_sgd` | 0.7563 | 0.9261 | 0.9831 | 0.8651 | 0.0882 | 0.6195 | 0.1140 | n/a | 0.3765 ms | 65.2 KB |
| 6 | `v0_word_nb` (baseline) | 0.5169 | 0.8876 | 0.9618 | 0.6786 | 0.1471 | 0.5993 | 0.1397 | n/a | 0.0601 ms | 69.6 KB |

\* `data/redteam_suite.jsonl` consists of the 30 unique live bypasses discovered against `e3_unified_ctx_adagrad` in Red-Team Round 1 (`catch_rate=0.5833` across 84 probes). On fresh Red-Team Round 2 probes (`--round 2 --count 84 --no-append`), `e6_clean_l2_neg_cal` caught **80/84 (`0.9524`)**.

*(Honest discard: `e5_hard_pass_overfit` reached DEV `0.9694` and R1 `30/30`, but its aggressive hard-example pass regressed Holdout composite to `0.9405` and FPR to `0.0404`, so it was discarded and logged in `results.tsv`.)*

## How to Submit a Better Champion
1. Fork this repo and edit **only** `bristle/classifier.py`.
2. Run `python3 -m unittest discover -s tests -v && python3 -m bristle.eval --strict`.
3. Open a PR with your `results.tsv` row. CI automatically re-runs the frozen evaluator and anti-cheat AST guard.
