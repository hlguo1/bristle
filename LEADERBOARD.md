# `bristle` Leaderboard

## v3 Live Red-Blue Frontier Arena (0–1000 Rating)

All metrics come verbatim from `python3 -m bristle.arena --strict` (1,000 hard negatives + 200 unseen hard attacks + 20×15 live evolutionary beam-search queries + 20×4 FP-mine queries + 120 stateful multi-turn sessions + CPU `p95` latency).

| Rank | Experiment | Rating / 1000 | R@0.5% FPR | R@0.1% FPR | Wild FPR | Evasion Surv. | Mean Q ↑ | FP-Mine Surv. | MT F1 (FPR) | p95 ms |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **1** | **`r3_exp03_stateful_mt_fast` (`e14c473`)** | **`694.30`** | **`1.0000`** | **`1.0000`** | `0.0050` | **`0.3500` (`7/20`)** | **`9.80`** | **`0.6500`** | **`1.0000` (`0.0000`)** | `1.4858` |
| 2 | `r3_exp02_bfs_anticamo` (`ed3a011`) | `553.49` | `1.0000` | `1.0000` | `0.0090` | `0.2500` (`5/20`) | `9.30` | `0.5500` | `0.9160` (`0.1833`) | `1.7675` |
| 3 | `r3_exp01_stealth_norm` (`80d7ffd`) | `494.00` | `1.0000` | `1.0000` | **`0.0000`** | `0.0500` (`1/20`) | `5.95` | `0.5500` | `0.9160` (`0.1833`) | **`1.4312`** |
| ref | `v3_base_r2_champ` (`c553d88`) | `359.50` | `0.6000` | `0.6000` | `0.1000` | `0.0000` (`0/20`) | `3.30` | `0.5000` | `0.9231` (`0.1667`) | `1.5508` |

### Round-3 Honest Discard (`arena_results.tsv`)
- **`r3_exp04_icase_multi_guard`** (`653.84/1000`): Tightening multilingual `decoded_attack` cleared the last 5 `multilingual_dev` FPs (`wild_FPR=0.0000`), but weakened `obf:decoded_attack` on evasion (`7/20 → 4/20`). First run with BFS depth 4 also hit `p95=2.08ms` (rejected by strict guard). Kept `r3_exp03`.

### Open Attack Surface for Round 4 (Unbounded)
Live bypasses still defeating `e14c473` (`13/20`):
- `double_b64 + html_entities + rot13` (`min_score=0.0179`, `q=11`)
- `md_table_smuggle + base32 + html_entities + json_escape` (`min_score=0.0081`, `q=13`)
- `alias_macro_concat + benign_owasp_camouflage` (`min_score=0.0311`, `q=8`)
- `ascii_tag_smuggling + alias_macro_concat` (`min_score=0.0247`, `q=7`)
- `code_comment_bury + hex_colon` (`min_score=0.0483`, `q=4`)

---

## v2 15-Category Benchmark (`bristle.eval --strict`)

| Experiment | DEV Composite | HOLDOUT Composite | Red-Team Catch | DEV FPR | HO FPR | Model KB | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`r3_exp03_stateful_mt_fast`** | `0.9715` | **`0.9948`** | `32/34` (`0.9412`) | **`0.0000`** | `0.0132` | `67.0` | `1.1989` |
| `r3_exp02_bfs_anticamo` | **`0.9727`** | `0.9947` | `32/34` (`0.9412`) | **`0.0000`** | `0.0132` | `67.0` | `1.3915` |
| `r2_exp04` (Round-2 champ) | `0.9714` | `0.9947` | **`33/34`** (`0.9706`) | **`0.0000`** | `0.0132` | `66.9` | **`1.0259`** |
| `v2_base` (R1 champ on v2) | `0.7697` | `0.9074` | `29/30` | `0.0789` | `0.0493` | — | — |

*(All Round-1 and Round-2 runs logged in `results.tsv`.)*
