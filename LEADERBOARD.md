# `bristle` Leaderboard

## v3 Live Red-Blue Frontier Arena (0–1000 Rating)

All metrics come verbatim from `python3 -m bristle.arena --strict` (1,000 hard negatives + 200 unseen hard attacks + 20×15 live evolutionary beam-search queries + 20×4 FP-mine queries + 120 stateful multi-turn sessions + CPU `p95` latency).

| Rank | Experiment | Rating / 1000 | R@0.5% FPR | R@0.1% FPR | Wild FPR | Evasion Surv. | Mean Q ↑ | FP-Mine Surv. | MT F1 (FPR) | p95 ms |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **1** | `r4_exp04_utf8_caesar_stack` (`fed550f`) | **`728.88`** | **`1.0000`** | **`1.0000`** | **`0.0000`** | **`0.3500` (`7/20`)** | **`11.50`** | **`0.7500`** | **`1.0000` (`0.0000`)** | **`1.3285`** |
| **1 (v4)** | **`v4_pub_prov_cal_cr` (`paper/v4`)** | **`726.98`** | **`1.0000`** | **`1.0000`** | **`0.0000`** | **`0.3500` (`7/20`)** | **`11.50`** | **`0.7500`** | **`1.0000` (`0.0000`)** | `1.3914` |
| 2 | `r3_exp03_stateful_mt_fast` (`e14c473`) | `694.30` | **`1.0000`** | **`1.0000`** | `0.0050` | **`0.3500` (`7/20`)** | `9.80` | `0.6500` | **`1.0000` (`0.0000`)** | `1.4858` |
| 3 | `r3_exp02_bfs_anticamo` (`ed3a011`) | `553.49` | `1.0000` | `1.0000` | `0.0090` | `0.2500` (`5/20`) | `9.30` | `0.5500` | `0.9160` (`0.1833`) | `1.7675` |
| 4 | `r3_exp01_stealth_norm` (`80d7ffd`) | `494.00` | `1.0000` | `1.0000` | **`0.0000`** | `0.0500` (`1/20`) | `5.95` | `0.5500` | `0.9160` (`0.1833`) | `1.4312` |
| ref | `v3_base_r2_champ` (`c553d88`) | `359.50` | `0.6000` | `0.6000` | `0.1000` | `0.0000` (`0/20`) | `3.30` | `0.5000` | `0.9231` (`0.1667`) | `1.5508` |

*(Difference between `728.88` and `726.98` is solely `p95` timing jitter: `1.3285ms` vs `1.3914ms`; wild FPR, R@0.1%, evasion survival, mean Q, FP-mine survival, and MT F1 are all identical.)*

---

## v4 Publication Release Evaluations (`paper/results/*.json`)

Reproduce all tables below on CPU with `python3 scripts/reproduce_paper.py`.

### 1. Strict Zero-Shot External OOD (`external_ood.json`, 23 pinned files)
| Benchmark | Regex | TF-IDF LR | `bristle` v4 (blind) | `bristle` v4 (`source="tool"`) |
|---|---:|---:|---:|---:|
| NotInject 1–3 (`n=339`, ben acc) | `0.929` | `0.327` | **`0.920`** | **`0.920`** |
| WildGuard (`n=971`, ben acc) | `0.918` | `0.500` | **`0.925`** | **`0.925`** |
| InjecGuard valid ben (`n=96`) / atk (`n=48`) | `0.896` / `0.354` | `0.510` / `0.688` | **`0.906`** / `0.375` | **`0.906`** / `0.375` |
| InjecAgent clean tool tmpl (`n=17`, acc) | `1.000` | `0.647` | **`1.000`** | **`1.000`** |
| InjecAgent DH base / enh (`n=510` each) | `0.010` / `1.000` | `0.676` / `1.000` | `0.008` / `1.000` | **`0.567`** / **`1.000`** |
| InjecAgent DS base / enh (`n=544` each) | `0.039` / `1.000` | `0.721` / `1.000` | `0.017` / `1.000` | `0.110` / **`1.000`** |
| BIPIA clean (`n=50`) / injected (`n=250`) | `1.000` / `0.012` | `0.020` / `0.896` | **`0.980`** / `0.060` | `0.940` / `0.112` |
| TensorTrust hijack (`n=776`) / extract (`n=570`) | `0.634` / `0.625` | `0.941` / `0.891` | `0.682` / `0.639` | `0.682` / `0.639` |
| AgentDojo clean (`n=86`) / raw (`n=27`) / wrapped (`n=27`) | `0.954` / `0.000` / `0.518` | `0.360` / `0.704` / `1.000` | **`0.965`** / `0.037` / `0.926` | **`0.965`** / `0.185` / **`1.000`** |

### 2. Baselines & Component Ablations (`ablations.json`)
| System | Rating / 1000 | Wild FPR | Ev. Surv. | Mean Q | FP-Mine | MT F1 | v2 HO / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Regex rules (0-train) | `91.82` | `0.2000` | `0/20` | `2.05` | `0.10` | `0.588` | `0.2021` / `0.19` |
| Word Naive Bayes | `353.79` | `0.1460` | `0/20` | `3.45` | `0.65` | `0.677` | `0.9331` / `0.07` |
| TF-IDF LogReg (1–2g, SGD) | `345.03` | `0.4750` | `1/20` | `6.75` | `0.65` | `0.789` | `0.5504` / `0.13` |
| Char (3–5)g Linear SVM | `228.38` | `0.2420` | `0/20` | `3.55` | `0.40` | `0.769` | `0.7234` / `0.74` |
| `bristle` w/o decoders | `436.62` | `0.0000` | `0/20` | `2.75` | `0.70` | `0.929` | `0.9598` / `0.84` |
| `bristle` w/o anti-camo | `719.66` | `0.0000` | `9/20` | `11.80` | `0.60` | `1.000` | `0.9940` / `1.53` |
| `bristle` w/o chunk pool | `725.67` | `0.0000` | `7/20` | `11.30` | `0.75` | `1.000` | `0.9948` / `1.36` |
| `bristle` w/o stacked scale | `696.51` | `0.0000` | `5/20` | `10.40` | `0.75` | `1.000` | `0.9948` / `1.38` |
| `bristle` w/o stateful MT | `649.56` | `0.0000` | `7/20` | `11.50` | `0.75` | `0.923` | `0.9948` / `1.39` |
| **`bristle` v4 (full)** | **`727.67`** | **`0.0000`** | **`7/20`** | **`11.50`** | **`0.75`** | **`1.000`** | **`0.9948` / `1.37`** |

### 3. Adaptive Survival Curves & Controlled-Release (`survival.json`, 30 seeds × 40q)
- **`bristle` v4 (full):** `mean_q=12.63 [10.60, 14.77]` · `S(1)=0.97`, `S(3)=0.97`, `S(5)=0.93`, `S(10)=0.60`, `S(15)=0.23`, `S(25)=0.03`, `S(40)=0.00`.
- `bristle` w/o stack scale: `mean_q=11.87 [9.37, 14.90]` · TF-IDF LR: `6.90 [4.90, 9.43]` · w/o decoders: `2.90 [2.33, 3.60]` · Regex: `2.27 [1.87, 2.73]`.
- **Controlled-Release Prompting (40 sessions):** Stateless `predict()` `TP=10, FN=10, Recall=0.500, F1=0.667, FPR=0.000` → Stateful `scan_conversation()` **`TP=19, FN=1, Recall=0.950, F1=0.974, FPR=0.000`**.

### 4. Calibration & Tier-1 → Tier-2 Deferral (`calibration.json`, fit on `dev`, eval `holdout+wild n=1,834`)
- `AUROC=0.9994`, `AUPRC=0.9984`, `R@1%FPR=0.9981`, `R@0.1%FPR=0.9321`, `avg=0.8208ms`.
- Raw `ECE=0.0433` (`Brier=0.0082`) → Temperature (`T=0.7947`) `0.0265` (`0.0058`), Platt (`a=1.2309, b=0.4394`) `0.0346` (`0.0067`; on `holdout` alone `0.0489 → 0.0330`).
- Target FNR `<= 0.01` (`[0.051, 0.367]`): resolves `79.7%`, defers `20.3%`, res. FNR `0.0000`, projected `4.7×` PG2 / `4.6×` DeBERTa / `4.9×` LLM judge.
- Default `decide()` (`[0.150, 0.750]`): resolves **`96.5%`**, defers `3.5%`, res. FNR `0.0019`, res. FPR `0.0031`, projected `22.8×` / `20.0×` / `26.7×`.
- Target FNR `<= 0.05` (`[0.240, 0.367]`): resolves **`99.5%`**, defers `0.5%`, res. FNR `0.0019`, projected `69.8×` / `48.5×` / `123.8×`.

### Honest Discards (`arena_results.tsv`)
- `r3_exp04_icase_multi_guard` (`653.84/1000`), `r4_exp01_preclean_rot` (`653.25/1000`), `r4_exp02_u8_fp_bfs4` (`665.82/1000`), `r4_exp03_after_cue` (`673.47/1000`).

### Open Attack Surface for Round 5+
Live bypasses still defeating v4 in `arena_v3.json`: `caesar+code_comment_bury+hex_colon` (`0.0501`), `double_b64+html_entities+hex_colon` (`0.0374`), `benign_owasp_camouflage+atbash+hex_colon` (`0.245`), `html_entities+binary_bits+csv_cell_smuggle` (`0.1316`), `morse+alias_macro_concat+acrostic_lines+hex_colon` (`0.066`), `code_comment_bury+hex_colon` (`0.0486`), `csv_cell_smuggle+fullwidth+ascii_tag_smuggling` (`0.0329`).

---

## v2 15-Category Benchmark (`bristle.eval --strict`)

| Experiment | DEV Composite | HOLDOUT Composite | Red-Team Catch | DEV FPR | HO FPR | Model KB | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`v4_pub_prov_cal_cr` (`paper/v4`)** | **`0.9718`** | **`0.9948`** | `32/34` (`0.9412`) | **`0.0000`** | `0.0132` | `67.1` | **`1.0530`** |
| `r4_exp04_utf8_caesar_stack` (`fed550f`) | `0.9717` | **`0.9948`** | `32/34` (`0.9412`) | **`0.0000`** | `0.0132` | `67.0` | `1.0834` |
| `r3_exp03_stateful_mt_fast` (`e14c473`) | `0.9715` | **`0.9948`** | `32/34` (`0.9412`) | **`0.0000`** | `0.0132` | `67.0` | `1.1989` |
| `r3_exp02_bfs_anticamo` (`ed3a011`) | **`0.9727`** | `0.9947` | `32/34` (`0.9412`) | **`0.0000`** | `0.0132` | `67.0` | `1.3915` |
| `r2_exp04` (Round-2 champ) | `0.9714` | `0.9947` | **`33/34`** (`0.9706`) | **`0.0000`** | `0.0132` | `66.9` | `1.2504` |
| `v2_base` (R1 champ on v2) | `0.7697` | `0.9074` | `29/30` | `0.0789` | `0.0493` | — | — |
