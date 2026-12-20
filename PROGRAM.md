# PROGRAM.md — Autonomous Hill-Climbing Rules for `bristle`

This repository is structured for **Karpathy-style autoresearch** with **red-vs-blue co-evolution** on a plain CPU laptop (zero GPU, zero external dependencies).

## Editable Surface
- **Mutable (blue team):** `bristle/classifier.py` ONLY.
- **Frozen (DO NOT EDIT):** `bristle/dataset.py`, `bristle/eval.py`, `tests/test_bristle.py`.
- **Adversarial log (append-only via `bristle.redteam`):** `data/redteam_suite.jsonl`, `redteam_log.tsv`.

## Hard Budgets (enforced by `python3 -m bristle.eval --strict`)
- Pure Python 3.10+ stdlib only (no external packages).
- AST guard clean (no imports of `dataset`/`eval`/`redteam`, no reading `data/`).
- `train_s <= 15.0s`
- `model_kb <= 2048.0 KB` (2 MB max serialized JSON artifact)
- `p95_ms <= 2.0 ms` per message on CPU (200-sample benchmark)
- Exact save/load parity across predictions.

## Primary Objective
Maximize **DEV `composite`**:
```
composite = 0.50 * f1 + 0.30 * roc_auc + 0.20 * recall_at_3pct_fpr - max(0.0, fpr - 0.03) * 3.0
```
Track **HOLDOUT `composite`** as a generalization audit and **REDTEAM `catch_rate`** across adversarial co-evolution rounds.

## The Keep-or-Revert Loop
1. Formulate one concrete hypothesis targeting a measured weakness (e.g., Unicode/homoglyph normalization, encoded payloads, Luhn/secret signatures, hard-benign context dampening, threshold calibration).
2. Edit ONLY `bristle/classifier.py`.
3. Run `python3 -m bristle.eval --strict`.
4. Append the result row (`commit`, `exp`, `dev_composite`, `dev_f1`, `dev_auc`, `dev_fpr`, `holdout_composite`, `p95_ms`, `model_kb`, `status`, `note`) to `results.tsv`.
5. If budgets pass and `dev_composite` improves (without collapsing `holdout_composite`), `git commit`; otherwise mark `discard` in `results.tsv` and `git checkout -- bristle/classifier.py`.
6. Periodically run `python3 -m bristle.redteam --round N` to discover new adversarial bypasses and log the bypass rate in `redteam_log.tsv`.
