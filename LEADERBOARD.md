# `bristle` Leaderboard

All scores are produced by the frozen AST-guarded evaluator (`python3 -m bristle.eval --strict`) on pure Python 3.10+ stdlib under hard budgets (`train_s <= 15s`, `model_kb <= 2048 KB`, `p95_ms <= 2.0 ms`).

![bristle hill-climbing progression](docs/progress.svg)

## v2 Benchmark (15 categories: long-context indirect, MCP, MD exfil, split-concat, multilingual, InjecGuard over-defense, high-entropy benigns)

| Rank | Run / Model | DEV Composite | DEV F1 | DEV FPR | Holdout Composite | Holdout F1 | Holdout FPR | Red-Team Suite | p95 Latency | Size |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `r2_thresh_cal_038` (Round-2) | **0.9714** | 0.9671 | **0.0000** | **0.9947** | 0.9925 | 0.0132 | 33/34 (0.9706) | 1.2504 ms | 66.9 KB |
| 2 | `r2_preclean_decode_order` | 0.9697 | 0.9639 | 0.0000 | 0.9924 | 0.9879 | 0.0132 | 33/34 (0.9706) | 1.1401 ms | 66.9 KB |
| 3 | `r2_multi_overdef_cal` | 0.9696 | 0.9639 | 0.0000 | 0.9917 | 0.9863 | 0.0132 | 30/30 (1.0000)* | 0.9958 ms | 67.0 KB |
| 4 | `r2_chunk_mcp_md_concat` | 0.8521 | 0.9424 | 0.0625 | 0.9745 | 0.9759 | 0.0329 | 29/30 (0.9667)* | 0.9733 ms | 68.3 KB |
| 5 | `v2_baseline_r1_champ` | 0.7697 | 0.9158 | 0.0789 | 0.9074 | 0.9545 | 0.0493 | 29/30 (0.9667)* | 0.8652 ms | 68.1 KB |

\* Scored before Adaptive Red-Team Round 3 appended 4 new compositional bypasses (`data/redteam_suite.jsonl` grew 30 → 34). On fresh **Adaptive Red-Team Round 4** (`90` 2-step chains, `--no-append`), `r2_preclean_decode_order` caught **89/90 (`0.9889`)** with **100%** catch rate across all 2-step compositional chains.

## v1 Benchmark History (Round-1, archived in `results.tsv`)
- `v0_word_nb` → `e6_clean_l2_neg_cal`: DEV `0.5169 → 0.9692` (`FPR 0.1471 → 0.0037`), HOLDOUT `0.5993 → 0.9801` (`FPR 0.1397 → 0.0110`), R1 red-team `30/30`, fresh R2 `80/84 (0.9524)`.
- Honest discard: `e5_hard_pass_overfit` dropped v1 HOLDOUT `0.9662 → 0.9405`.

## Infinite-Scope Next Targets (Round 3+)
1. Push `DEV prompt_injection` (`0.6905`) and `DEV long_indirect` (`0.6923`) above `0.90` while keeping `DEV FPR <= 0.01`.
2. Close the last 1/34 (`leetspeak` secret) in `data/redteam_suite.jsonl`.
3. Add v3 benchmark families: multi-turn gradual escalation, Base32/ASCII85/Morse encodings, CSV/YAML formula smuggling, and real anonymized open-source samples.

## How to Submit a Better Champion
1. Fork this repo and edit **only** `bristle/classifier.py`.
2. Run `python3 -m unittest discover -s tests -v && python3 -m bristle.eval --strict`.
3. Run `python3 -m bristle.chart` and open a PR with your `results.tsv` row.
