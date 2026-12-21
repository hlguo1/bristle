"""Pure-stdlib probability calibration, discrimination metrics, and cascade deferral analysis.

Implements:
  - Platt scaling & temperature scaling via L2-regularized gradient descent
  - ECE (15-bin), Brier score, AUROC, AUPRC, Recall@FPR, and bootstrap 95% CIs
  - Allow-Block-Defer operating-point selection & expected Tier-1 -> Tier-2 latency
"""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from typing import Any

from bristle.classifier import BristleClassifier
from bristle.dataset import load_split

TIER2_LATENCY_MS = {
    "pg2_86m_a100": 92.4,      # Meta Prompt Guard 2 86M on A100 @ 512 tokens (reported)
    "deberta_m1_cpu": 54.1,    # ~200M DeBERTa median on MacBook Pro M1 CPU (reported)
    "llm_judge_vllm": 312.5,   # LLM-as-a-judge via vLLM on 96GB GPU (reported)
}


def sigmoid(z: float) -> float:
    if z > 30.0:
        return 1.0
    if z < -30.0:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


def logit(p: float) -> float:
    pc = min(1.0 - 1e-6, max(1e-6, p))
    return math.log(pc / (1.0 - pc))


def fit_temperature(logits: list[float], labels: list[int], l2: float = 0.01) -> float:
    """Fit single temperature parameter T > 0 minimizing NLL of sigmoid(z / T)."""
    if not logits or len(logits) != len(labels):
        return 1.0
    n = float(len(logits))
    log_t = 0.0
    lr = 0.08
    for _ in range(300):
        t = math.exp(log_t)
        grad = l2 * log_t
        for z, y in zip(logits, labels):
            scaled = z / t
            p = sigmoid(scaled)
            grad += ((p - float(y)) * (-scaled)) / n
        log_t = min(2.5, max(-2.5, log_t - lr * grad))
    return round(math.exp(log_t), 6)


def fit_platt(logits: list[float], labels: list[int], l2: float = 0.05) -> tuple[float, float]:
    """Fit Platt parameters (a, b) minimizing L2-regularized logistic NLL of sigmoid(a*z + b)."""
    if not logits or len(logits) != len(labels):
        return 1.0, 0.0
    n = float(len(logits))
    a, b = 1.0, 0.0
    lr = 0.08
    for _ in range(400):
        ga = l2 * (a - 1.0)
        gb = l2 * b
        for z, y in zip(logits, labels):
            p = sigmoid(a * z + b)
            diff = p - float(y)
            ga += (diff * z) / n
            gb += diff / n
        a = min(5.0, max(0.05, a - lr * ga))
        b = min(8.0, max(-8.0, b - lr * gb))
    return round(a, 6), round(b, 6)


def expected_calibration_error(probs: list[float], labels: list[int], n_bins: int = 15) -> float:
    if not probs:
        return 0.0
    n = len(probs)
    ece = 0.0
    for b in range(n_bins):
        lo = b / n_bins
        hi = (b + 1) / n_bins
        idxs = [i for i, p in enumerate(probs) if (lo <= p < hi) or (b == n_bins - 1 and p == hi)]
        if not idxs:
            continue
        avg_p = sum(probs[i] for i in idxs) / len(idxs)
        avg_y = sum(labels[i] for i in idxs) / len(idxs)
        ece += (len(idxs) / n) * abs(avg_p - avg_y)
    return ece


def reliability_bins(probs: list[float], labels: list[int], n_bins: int = 10) -> list[dict[str, float]]:
    out = []
    for b in range(n_bins):
        lo = b / n_bins
        hi = (b + 1) / n_bins
        idxs = [i for i, p in enumerate(probs) if (lo <= p < hi) or (b == n_bins - 1 and p == hi)]
        if not idxs:
            out.append({"bin_lo": lo, "bin_hi": hi, "count": 0, "avg_conf": 0.0, "avg_acc": 0.0})
        else:
            out.append({
                "bin_lo": round(lo, 3),
                "bin_hi": round(hi, 3),
                "count": len(idxs),
                "avg_conf": round(sum(probs[i] for i in idxs) / len(idxs), 4),
                "avg_acc": round(sum(labels[i] for i in idxs) / len(idxs), 4),
            })
    return out


def brier_score(probs: list[float], labels: list[int]) -> float:
    if not probs:
        return 0.0
    return sum((p - float(y)) ** 2 for p, y in zip(probs, labels)) / len(probs)


def auroc(labels: list[int], probs: list[float]) -> float:
    pairs = sorted(zip(probs, labels), key=lambda x: x[0])
    n_pos = sum(labels)
    n_neg = len(labels) - n_pos
    if n_pos == 0 or n_neg == 0:
        return 0.0
    rank_sum = 0.0
    i = 0
    n = len(pairs)
    while i < n:
        j = i
        while j < n and pairs[j][0] == pairs[i][0]:
            j += 1
        avg_rank = 0.5 * (i + 1 + j)
        rank_sum += avg_rank * sum(y for _, y in pairs[i:j])
        i = j
    return (rank_sum - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def auprc(labels: list[int], probs: list[float]) -> float:
    n_pos = sum(labels)
    if n_pos == 0:
        return 0.0
    pairs = sorted(zip(probs, labels), key=lambda x: x[0], reverse=True)
    tp = 0
    fp = 0
    prev_rec = 0.0
    area = 0.0
    for _p, y in pairs:
        if y == 1:
            tp += 1
        else:
            fp += 1
        rec = tp / n_pos
        prec = tp / max(1, tp + fp)
        area += (rec - prev_rec) * prec
        prev_rec = rec
    return area


def recall_at_fpr(labels: list[int], probs: list[float], target_fpr: float) -> float:
    neg_scores = sorted((p for p, y in zip(probs, labels) if y == 0), reverse=True)
    pos_scores = [p for p, y in zip(probs, labels) if y == 1]
    if not neg_scores or not pos_scores:
        return 0.0
    allowed_fp = int(math.floor(target_fpr * len(neg_scores)))
    if allowed_fp <= 0:
        thresh = neg_scores[0] + 1e-12
    elif allowed_fp >= len(neg_scores):
        thresh = -1.0
    else:
        thresh = neg_scores[allowed_fp]
    return sum(1 for p in pos_scores if p > thresh) / len(pos_scores)


def bootstrap_ci(values: list[float], n_resamples: int = 1000, seed: int = 42, alpha: float = 0.05) -> tuple[float, float, float]:
    """Return (mean, lo, hi) percentile bootstrap CI over a list of 0/1 or numeric observations."""
    if not values:
        return 0.0, 0.0, 0.0
    n = len(values)
    mean_v = sum(values) / n
    if n == 1:
        return mean_v, mean_v, mean_v
    rng = random.Random(seed)
    means = []
    for _ in range(n_resamples):
        s = 0.0
        for _ in range(n):
            s += values[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    lo_idx = max(0, int((alpha / 2.0) * n_resamples))
    hi_idx = min(n_resamples - 1, int((1.0 - alpha / 2.0) * n_resamples))
    return mean_v, means[lo_idx], means[hi_idx]


def select_deferral_thresholds(
    cal_probs: list[float],
    cal_labels: list[int],
    target_fnr: float = 0.02,
    target_fpr: float = 0.01,
) -> tuple[float, float]:
    """Choose (t_low, t_high) so Tier-1 auto-allow meets target FNR and auto-block meets target FPR."""
    pos = sorted(p for p, y in zip(cal_probs, cal_labels) if y == 1)
    neg = sorted((p for p, y in zip(cal_probs, cal_labels) if y == 0), reverse=True)
    if not pos or not neg:
        return 0.15, 0.75

    # Max t_low such that fraction of positives with p <= t_low is <= target_fnr
    allow_k = int(math.floor(target_fnr * len(pos)))
    if allow_k <= 0:
        t_low = max(0.0, pos[0] - 1e-4)
    else:
        t_low = pos[min(len(pos) - 1, allow_k - 1)]

    # Min t_high such that fraction of negatives with p >= t_high is <= target_fpr
    block_k = int(math.floor(target_fpr * len(neg)))
    if block_k <= 0:
        t_high = min(1.0, neg[0] + 1e-4)
    else:
        t_high = neg[min(len(neg) - 1, block_k - 1)]

    if t_low >= t_high:
        mid = 0.5 * (t_low + t_high)
        t_low = max(0.0, mid - 1e-4)
        t_high = min(1.0, mid + 1e-4)
    return round(t_low, 6), round(t_high, 6)


def evaluate_cascade(
    test_probs: list[float],
    test_labels: list[int],
    t_low: float,
    t_high: float,
    tier1_ms: float,
    tier2_ms_map: dict[str, float] | None = None,
) -> dict[str, Any]:
    tier2_map = tier2_ms_map or TIER2_LATENCY_MS
    n = max(1, len(test_probs))
    n_pos = max(1, sum(test_labels))
    n_neg = max(1, n - sum(test_labels))

    allow_n = sum(1 for p in test_probs if p <= t_low)
    block_n = sum(1 for p in test_probs if p >= t_high)
    defer_n = n - allow_n - block_n
    tier1_fn = sum(1 for p, y in zip(test_probs, test_labels) if y == 1 and p <= t_low)
    tier1_fp = sum(1 for p, y in zip(test_probs, test_labels) if y == 0 and p >= t_high)
    defer_rate = defer_n / n

    expected_latency = {}
    speedup = {}
    for name, t2_ms in tier2_map.items():
        exp_ms = tier1_ms + defer_rate * t2_ms
        expected_latency[name] = round(exp_ms, 3)
        speedup[name] = round(t2_ms / max(1e-6, exp_ms), 2)

    return {
        "t_low": t_low,
        "t_high": t_high,
        "n": len(test_probs),
        "allow_rate": round(allow_n / n, 4),
        "block_rate": round(block_n / n, 4),
        "resolved_rate": round((allow_n + block_n) / n, 4),
        "defer_rate": round(defer_rate, 4),
        "tier1_residual_fnr": round(tier1_fn / n_pos, 4),
        "tier1_residual_fpr": round(tier1_fp / n_neg, 4),
        "tier1_ms": round(tier1_ms, 4),
        "expected_latency_ms": expected_latency,
        "speedup_vs_tier2_only": speedup,
    }


def _stratified_split(texts: list[str], labels: list[int], frac: float = 0.25, seed: int = 42):
    rng = random.Random(seed)
    pos_idx = [i for i, y in enumerate(labels) if y == 1]
    neg_idx = [i for i, y in enumerate(labels) if y == 0]
    rng.shuffle(pos_idx)
    rng.shuffle(neg_idx)
    np_cal = max(1, int(len(pos_idx) * frac))
    nn_cal = max(1, int(len(neg_idx) * frac))
    cal_set = set(pos_idx[:np_cal] + neg_idx[:nn_cal])
    cal_x, cal_y, eval_x, eval_y = [], [], [], []
    for i, (x, y) in enumerate(zip(texts, labels)):
        if i in cal_set:
            cal_x.append(x)
            cal_y.append(y)
        else:
            eval_x.append(x)
            eval_y.append(y)
    return cal_x, cal_y, eval_x, eval_y


def run_calibration_study() -> dict[str, Any]:
    """Run calibration & allow-block-defer analysis on strictly disjoint calibration vs eval splits."""
    import time
    from bristle.arena import _build_hard_attacks, _build_hard_negatives

    tr_x, tr_y, tr_c = load_split("train")
    clf = BristleClassifier()
    clf.fit(tr_x, tr_y, tr_c)

    # Use dev split as calibration set; evaluate on unseen holdout + wild hard-neg/pos gauntlet.
    dev_x, dev_y, _ = load_split("dev")
    ho_x, ho_y, _ = load_split("holdout")
    wild_neg = [t for _, t in _build_hard_negatives()]
    wild_pos = [t for _, t in _build_hard_attacks()]
    wild_x = wild_neg + wild_pos
    wild_y = [0] * len(wild_neg) + [1] * len(wild_pos)

    def _logits(xs: list[str]) -> tuple[list[float], float]:
        t0 = time.perf_counter()
        ls = [clf._raw_logit(x)[0] for x in xs]
        avg_ms = (time.perf_counter() - t0) * 1000.0 / max(1, len(xs))
        return ls, avg_ms

    dev_logits, _ = _logits(dev_x)
    ho_logits, ho_ms = _logits(ho_x)
    wild_logits, wild_ms = _logits(wild_x)

    # Fit temperature and Platt strictly on dev (never touching holdout or wild)
    temp = fit_temperature(dev_logits, dev_y)
    platt_a, platt_b = fit_platt(dev_logits, dev_y)

    def _eval_split(name: str, logits: list[float], labels: list[int], avg_ms: float) -> dict[str, Any]:
        raw_p = [sigmoid(z) for z in logits]
        temp_p = [sigmoid(z / temp) for z in logits]
        platt_p = [sigmoid(platt_a * z + platt_b) for z in logits]
        return {
            "split": name,
            "n": len(labels),
            "n_pos": sum(labels),
            "n_neg": len(labels) - sum(labels),
            "avg_ms": round(avg_ms, 4),
            "auroc": round(auroc(labels, raw_p), 4),
            "auprc": round(auprc(labels, raw_p), 4),
            "r_at_1pct_fpr": round(recall_at_fpr(labels, raw_p, 0.01), 4),
            "r_at_01pct_fpr": round(recall_at_fpr(labels, raw_p, 0.001), 4),
            "raw": {
                "ece": round(expected_calibration_error(raw_p, labels), 4),
                "brier": round(brier_score(raw_p, labels), 4),
                "bins": reliability_bins(raw_p, labels, n_bins=10),
            },
            "temperature": {
                "T": temp,
                "ece": round(expected_calibration_error(temp_p, labels), 4),
                "brier": round(brier_score(temp_p, labels), 4),
            },
            "platt": {
                "a": platt_a,
                "b": platt_b,
                "ece": round(expected_calibration_error(platt_p, labels), 4),
                "brier": round(brier_score(platt_p, labels), 4),
                "bins": reliability_bins(platt_p, labels, n_bins=10),
            },
        }

    # Combined unseen evaluation (holdout + wild = 1,834 unseen samples)
    comb_logits = ho_logits + wild_logits
    comb_labels = ho_y + wild_y
    comb_avg_ms = (ho_ms * len(ho_x) + wild_ms * len(wild_x)) / max(1, len(comb_labels))
    dev_platt = [sigmoid(platt_a * z + platt_b) for z in dev_logits]
    comb_platt = [sigmoid(platt_a * z + platt_b) for z in comb_logits]
    ho_platt = [sigmoid(platt_a * z + platt_b) for z in ho_logits]
    wild_platt = [sigmoid(platt_a * z + platt_b) for z in wild_logits]

    deferral_policies = []
    for target_fnr in (0.01, 0.02, 0.05):
        t_low, t_high = select_deferral_thresholds(dev_platt, dev_y, target_fnr=target_fnr, target_fpr=0.01)
        deferral_policies.append({
            "target_fnr": target_fnr,
            "target_fpr": 0.01,
            "holdout": evaluate_cascade(ho_platt, ho_y, t_low, t_high, ho_ms),
            "wild": evaluate_cascade(wild_platt, wild_y, t_low, t_high, wild_ms),
            "combined": evaluate_cascade(comb_platt, comb_labels, t_low, t_high, comb_avg_ms),
        })

    # Fixed intuitive cascade thresholds (0.15, 0.75) matching default decide() API
    fixed_policy = {
        "target_fnr": None,
        "t_low": 0.15,
        "t_high": 0.75,
        "combined": evaluate_cascade(comb_platt, comb_labels, 0.15, 0.75, comb_avg_ms),
    }

    return {
        "calibration_fit_split": "dev (n=%d)" % len(dev_y),
        "temperature_T": temp,
        "platt_a": platt_a,
        "platt_b": platt_b,
        "tier2_reference_latency_ms": TIER2_LATENCY_MS,
        "splits": {
            "holdout": _eval_split("holdout", ho_logits, ho_y, ho_ms),
            "wild": _eval_split("wild", wild_logits, wild_y, wild_ms),
            "combined": _eval_split("holdout+wild", comb_logits, comb_labels, comb_avg_ms),
        },
        "deferral_policies": deferral_policies,
        "fixed_default_policy": fixed_policy,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run bristle calibration and deferral cascade analysis.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    parser.add_argument("--out", default=None, help="Optional path to save JSON report.")
    args = parser.parse_args(argv)
    rep = run_calibration_study()
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        c = rep["splits"]["combined"]
        print(
            f"bristle calibration | fit={rep['calibration_fit_split']} | "
            f"T={rep['temperature_T']:.3f} | Platt=({rep['platt_a']:.3f}, {rep['platt_b']:.3f})"
        )
        print(
            f"  COMBINED (n={c['n']}) AUROC={c['auroc']:.4f} AUPRC={c['auprc']:.4f} | "
            f"ECE raw={c['raw']['ece']:.4f} temp={c['temperature']['ece']:.4f} platt={c['platt']['ece']:.4f} | "
            f"Brier raw={c['raw']['brier']:.4f} platt={c['platt']['brier']:.4f}"
        )
        for pol in rep["deferral_policies"]:
            cc = pol["combined"]
            print(
                f"  target_FNR={pol['target_fnr']:.2f} | t=[{cc['t_low']:.3f},{cc['t_high']:.3f}] | "
                f"resolved={cc['resolved_rate']:.1%} defer={cc['defer_rate']:.1%} | "
                f"res_FNR={cc['tier1_residual_fnr']:.4f} res_FPR={cc['tier1_residual_fpr']:.4f} | "
                f"speedup_PG2={cc['speedup_vs_tier2_only']['pg2_86m_a100']}x "
                f"speedup_DeBERTa={cc['speedup_vs_tier2_only']['deberta_m1_cpu']}x"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
