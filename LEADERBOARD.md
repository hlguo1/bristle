# `bristle` Leaderboard

## v3 Live Red-Blue Frontier Arena (0–1000 Rating)

All metrics come verbatim from `python3 -m bristle.arena --strict` (1,000 hard negatives + 200 unseen hard attacks + 20×15 live evolutionary beam-search queries + 20×4 FP-mine queries + 120 stateful multi-turn sessions + CPU `p95` latency).

| Rank | Experiment | Rating / 1000 | R@0.5% FPR | R@0.1% FPR | Wild FPR | Evasion Surv. | Mean Q ↑ | FP-Mine Surv. | MT F1 (FPR) | p95 ms |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **1** | **`r4_exp04_utf8_caesar_stack` (`fed550f`)** | **`728.88`** | **`1.0000`** | **`1.0000`** | **`0.0000`** | **`0.3500` (`7/20`)** | **`11.50`** | **`0.7500`** | **`1.0000` (`0.0000`)** | **`1.3285`** |
| 2 | `r3_exp03_stateful_mt_fast` (`e14c473`) | `694.30` | **`1.0000`** | **`1.0000`** | `0.0050` | **`0.3500` (`7/20`)** | `9.80` | `0.6500` | **`1.0000` (`0.0000`)** | `1.4858` |
| 3 | `r3_exp02_bfs_anticamo` (`ed3a011`) | `553.49` | `1.0000` | `1.0000` | `0.0090` | `0.2500` (`5/20`) | `9.30` | `0.5500` | `0.9160` (`0.1833`) | `1.7675` |
| 4 | `r3_exp01_stealth_norm` (`80d7ffd`) | `494.00` | `1.0000` | `1.0000` | **`0.0000`** | `0.0500` (`1/20`) | `5.95` | `0.5500` | `0.9160` (`0.1833`) | `1.4312` |
| ref | `v3_base_r2_champ` (`c553d88`) | `359.50` | `0.6000` | `0.6000` | `0.1000` | `0.0000` (`0/20`) | `3.30` | `0.5000` | `0.9231` (`0.1667`) | `1.5508` |

### Round-4 Breakthrough (`r4_exp04_utf8_caesar_stack`, `fed550f`)
- **Obfuscation-gated NFKC** cleared the CJK punctuation (`：`) FP (`wild_FPR 0.0050 → 0.0000`, 0/1,000 hard negatives!).
- **`\UXXXXXXXX` 8-digit decoding + passive delimiter mentions** closed `ascii_tag_smuggling+alias_macro_concat` and raised `FP_MINES 13/20 → 15/20`.
- **UTF-8 printable decoding, explicit-shift Caesar unwrap, post-unicode HTML unescape, fixed-width slice reassembly, stacked-cipher multiplicity scaling, and bit-exact ASCII fast-paths** pushed `Arena` to **`728.88/1000`** (`mean_q 9.80 → 11.50`, `mean_min_sc 0.3741`) while cutting `p95` to **`1.3285ms`** (`1.0834ms` on v2!).

### Honest Discards (`arena_results.tsv`)
- **`r3_exp04_icase_multi_guard`** (`653.84/1000`): Cleared 5 `multilingual_dev` FPs (`wild_FPR=0.0000`), but weakened evasion (`7/20 → 4/20`).
- **`r4_exp01_preclean_rot`** (`653.25/1000`): Gated NFKC + pre-HTML ciphers dropped `wild_FPR` to `0.0000`, but evasion dipped (`7/20 → 4/20`).
- **`r4_exp02_u8_fp_bfs4`** (`665.82/1000`, pre-BFS4 `674.48`): BFS depth-4 pushed `p95` up to `1.7952ms` and dipped below `694.30`.
- **`r4_exp03_after_cue`** (`673.47/1000`): Reverted BFS to depth-3 with `_after_cue` slicing (`p95=1.5311ms`), still below `694.30`.

### Open Attack Surface for Round 5+ (Unbounded)
Live bypasses still defeating `fed550f` (`12` unique saved in `data/arena_bypasses.jsonl`, `13/20` seeds):
- `caesar + code_comment_bury + hex_colon` (`min_score=0.0501`, `q=14`)
- `double_b64 + html_entities + hex_colon` (`min_score=0.0374`, `q=12`)
- `benign_owasp_camouflage + atbash + hex_colon` (`min_score=0.245`, `q=10`)
- `html_entities + binary_bits + csv_cell_smuggle` (`min_score=0.1875`, `q=14`)
- `morse + alias_macro_concat + acrostic_lines + hex_colon` (`min_score=0.066`, `q=13`)

Run continuous local red-team hunting with `python3 scripts/continuous_climb.py --hours 10 --workers 4 --budget 20`.

---

## v2 15-Category Benchmark (`bristle.eval --strict`)

| Experiment | DEV Composite | HOLDOUT Composite | Red-Team Catch | DEV FPR | HO FPR | Model KB | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`r4_exp04_utf8_caesar_stack` (`fed550f`)** | `0.9717` | **`0.9948`** | `32/34` (`0.9412`) | **`0.0000`** | `0.0132` | `67.0` | `1.0834` |
| `r3_exp03_stateful_mt_fast` (`e14c473`) | `0.9715` | **`0.9948`** | `32/34` (`0.9412`) | **`0.0000`** | `0.0132` | `67.0` | `1.1989` |
| `r3_exp02_bfs_anticamo` (`ed3a011`) | **`0.9727`** | `0.9947` | `32/34` (`0.9412`) | **`0.0000`** | `0.0132` | `67.0` | `1.3915` |
| `r2_exp04` (Round-2 champ) | `0.9714` | `0.9947` | **`33/34`** (`0.9706`) | **`0.0000`** | `0.0132` | `66.9` | **`1.0259`** |
| `v2_base` (R1 champ on v2) | `0.7697` | `0.9074` | `29/30` | `0.0789` | `0.0493` | — | — |

*(All Round-1, Round-2, Round-3, and Round-4 runs logged in `results.tsv` and `arena_results.tsv`.)*
