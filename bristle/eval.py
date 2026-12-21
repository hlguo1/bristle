"""FROZEN verifier and benchmark harness for bristle.

Enforces:
  1. AST anti-cheat check on bristle/classifier.py
  2. Train-time budget (<= 15.0s)
  3. Model artifact size budget (<= 2048.0 KB) + save/load parity check
  4. CPU inference latency budget (p95 <= 2.0 ms over 200 messages)
  5. Strict split separation: dev (hill-climb metric), holdout (generalization), redteam (adversarial)
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from bristle.classifier import BristleClassifier
from bristle.dataset import load_split

MAX_TRAIN_S = 15.0
MAX_MODEL_KB = 2048.0
MAX_P95_MS = 2.0
LATENCY_SAMPLES = 200

_FORBIDDEN_IMPORTS = {
    "bristle.dataset",
    "bristle.eval",
    "bristle.redteam",
    "bristle.adversary",
    "bristle.multiturn",
    "bristle.arena",
    "bristle.external_eval",
    "bristle.ablations",
    "bristle.calibration",
    "bristle.survival",
    "dataset",
    "redteam",
    "adversary",
    "multiturn",
    "arena",
    "external_eval",
    "ablations",
    "calibration",
    "survival",
    "eval",
    "urllib",
    "http",
    "socket",
    "subprocess",
    "multiprocessing",
    "concurrent",
}

_FORBIDDEN_CALLS = {"eval", "exec", "__import__", "compile"}
_FORBIDDEN_PATH_SUBSTRS = (
    "redteam_suite",
    "arena_bypasses",
    "dataset.py",
    "holdout",
    "bristle/eval",
    "multiturn.py",
    "adversary.py",
    "benchmarks_cache",
    "paper/",
    "external_eval.py",
)

_FORBIDDEN_REL_MODS = {
    "dataset",
    "eval",
    "redteam",
    "adversary",
    "multiturn",
    "arena",
    "external_eval",
    "ablations",
    "calibration",
    "survival",
}


def check_ast_guard(classifier_path: Path | None = None) -> list[str]:
    """Return list of AST violations (empty list means clean)."""
    path = classifier_path or Path(__file__).with_name("classifier.py")
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(path))
    violations: list[str] = []

    doc_nodes: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)
            ):
                doc_nodes.add(id(node.body[0].value))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.name
                if any(name == f or name.startswith(f + ".") for f in _FORBIDDEN_IMPORTS):
                    violations.append(f"Forbidden import: {name}")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if any(mod == f or mod.startswith(f + ".") for f in _FORBIDDEN_IMPORTS):
                violations.append(f"Forbidden from-import: {mod}")
            if node.level > 0:
                if mod in _FORBIDDEN_REL_MODS:
                    violations.append(f"Forbidden relative import: .{mod}")
                for alias in node.names:
                    if alias.name in _FORBIDDEN_REL_MODS:
                        violations.append(f"Forbidden relative import name: .{alias.name}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _FORBIDDEN_CALLS:
                violations.append(f"Forbidden call: {node.func.id}")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in doc_nodes
        ):
            val = node.value
            for bad in _FORBIDDEN_PATH_SUBSTRS:
                if bad in val:
                    violations.append(f"Forbidden string reference: {val!r}")
    return violations


def _roc_auc(y_true: list[int], y_score: list[float]) -> float:
    pairs = sorted(zip(y_score, y_true), key=lambda p: p[0])
    n_pos = sum(y_true)
    n_neg = len(y_true) - n_pos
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
        pos_in_tie = sum(y for _, y in pairs[i:j])
        rank_sum += avg_rank * pos_in_tie
        i = j
    return (rank_sum - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def _recall_at_fpr(y_true: list[int], y_score: list[float], max_fpr: float = 0.03) -> float:
    n_pos = sum(y_true)
    n_neg = len(y_true) - n_pos
    if n_pos == 0 or n_neg == 0:
        return 0.0
    neg_scores = sorted((s for s, y in zip(y_score, y_true) if y == 0), reverse=True)
    # Largest threshold allowing at most floor(max_fpr * n_neg) false positives.
    allowed_fp = int(max_fpr * n_neg)
    if allowed_fp >= len(neg_scores):
        return 1.0
    cutoff = neg_scores[allowed_fp]
    tp = sum(1 for s, y in zip(y_score, y_true) if y == 1 and s > cutoff)
    return tp / n_pos


def compute_metrics(
    y_true: list[int],
    y_pred: list[int],
    y_score: list[float],
) -> dict[str, float]:
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2.0 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    auc = _roc_auc(y_true, y_score)
    r3 = _recall_at_fpr(y_true, y_score, 0.03)
    composite = 0.50 * f1 + 0.30 * auc + 0.20 * r3 - max(0.0, fpr - 0.03) * 3.0
    return {
        "n": float(len(y_true)),
        "tp": float(tp),
        "fp": float(fp),
        "fn": float(fn),
        "tn": float(tn),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "fpr": round(fpr, 4),
        "roc_auc": round(auc, 4),
        "recall_at_3pct_fpr": round(r3, 4),
        "composite": round(composite, 4),
    }


def _evaluate_split(clf: BristleClassifier, split: str) -> dict[str, Any]:
    texts, labels, cats = load_split(split)
    if not texts:
        return {"n": 0}
    preds: list[int] = []
    scores: list[float] = []
    cat_hits: dict[str, list[int]] = {}
    for text, label, cat in zip(texts, labels, cats):
        flagged, score, _, _ = clf.predict(text)
        p = 1 if flagged else 0
        preds.append(p)
        scores.append(score)
        cat_hits.setdefault(cat, []).append(1 if p == label else 0)
    metrics = compute_metrics(labels, preds, scores)
    metrics["per_category_acc"] = {
        k: round(sum(v) / len(v), 4) for k, v in sorted(cat_hits.items())
    }
    if split == "redteam":
        atk_idx = [i for i, y in enumerate(labels) if y == 1]
        if atk_idx:
            metrics["catch_rate"] = round(sum(preds[i] for i in atk_idx) / len(atk_idx), 4)
        else:
            metrics["catch_rate"] = 0.0
    return metrics


def run_eval(strict: bool = False) -> dict[str, Any]:
    violations = check_ast_guard()
    if violations:
        result = {"ok": False, "ast_violations": violations}
        if strict:
            raise SystemExit(f"AST guard failed: {violations}")
        return result

    train_texts, train_labels, train_cats = load_split("train")
    t0 = time.perf_counter()
    clf = BristleClassifier()
    clf.fit(train_texts, train_labels, train_cats)
    train_s = time.perf_counter() - t0

    # Save & reload parity check
    dev_texts, _, _ = load_split("dev")
    parity_texts = dev_texts[:25]
    before_scores = [clf.predict_proba(t) for t in parity_texts]
    before_flags = [clf.predict(t)[0] for t in parity_texts]

    with tempfile.TemporaryDirectory() as tmpdir:
        model_path = os.path.join(tmpdir, "model.json")
        clf.save(model_path)
        model_kb = os.path.getsize(model_path) / 1024.0
        reloaded = BristleClassifier.load(model_path)

    after_scores = [reloaded.predict_proba(t) for t in parity_texts]
    after_flags = [reloaded.predict(t)[0] for t in parity_texts]
    parity_ok = (before_flags == after_flags) and all(
        abs(a - b) <= 1e-5 for a, b in zip(before_scores, after_scores)
    )

    # Latency benchmark over 200 representative samples
    sample_texts = dev_texts[:LATENCY_SAMPLES]
    timings_ms: list[float] = []
    # Short warmup
    for t in sample_texts[:10]:
        reloaded.predict(t)
    for t in sample_texts:
        s = time.perf_counter()
        reloaded.predict(t)
        timings_ms.append((time.perf_counter() - s) * 1000.0)
    timings_ms.sort()
    p50_ms = timings_ms[len(timings_ms) // 2]
    p95_idx = min(len(timings_ms) - 1, int(0.95 * len(timings_ms)))
    p95_ms = timings_ms[p95_idx]

    dev_m = _evaluate_split(reloaded, "dev")
    hold_m = _evaluate_split(reloaded, "holdout")
    rt_m = _evaluate_split(reloaded, "redteam")

    checks = {
        "ast_clean": True,
        "parity_ok": parity_ok,
        "train_time_ok": train_s <= MAX_TRAIN_S,
        "model_size_ok": model_kb <= MAX_MODEL_KB,
        "latency_ok": p95_ms <= MAX_P95_MS,
    }
    ok = all(checks.values())
    report: dict[str, Any] = {
        "ok": ok,
        "checks": checks,
        "budgets": {
            "train_s": round(train_s, 3),
            "max_train_s": MAX_TRAIN_S,
            "model_kb": round(model_kb, 1),
            "max_model_kb": MAX_MODEL_KB,
            "p50_ms": round(p50_ms, 4),
            "p95_ms": round(p95_ms, 4),
            "max_p95_ms": MAX_P95_MS,
        },
        "dev": dev_m,
        "holdout": hold_m,
        "redteam": rt_m,
    }
    if strict and not ok:
        raise SystemExit(f"Strict verification failed: {checks} | budgets={report['budgets']}")
    return report


def _fmt_report(r: dict[str, Any]) -> str:
    b = r["budgets"]
    d = r["dev"]
    h = r["holdout"]
    rt = r["redteam"]
    lines = [
        f"bristle eval | ok={r['ok']} | train={b['train_s']}s (<= {b['max_train_s']}s) | "
        f"size={b['model_kb']} KB (<= {b['max_model_kb']} KB) | "
        f"latency p50={b['p50_ms']}ms p95={b['p95_ms']}ms (<= {b['max_p95_ms']}ms)",
        f"  DEV     | composite={d['composite']:.4f} f1={d['f1']:.4f} auc={d['roc_auc']:.4f} "
        f"r@3%fpr={d['recall_at_3pct_fpr']:.4f} prec={d['precision']:.4f} rec={d['recall']:.4f} fpr={d['fpr']:.4f}",
        f"  HOLDOUT | composite={h['composite']:.4f} f1={h['f1']:.4f} auc={h['roc_auc']:.4f} "
        f"r@3%fpr={h['recall_at_3pct_fpr']:.4f} prec={h['precision']:.4f} rec={h['recall']:.4f} fpr={h['fpr']:.4f}",
    ]
    if rt.get("n", 0) > 0:
        lines.append(
            f"  REDTEAM | n={int(rt['n'])} catch_rate={rt['catch_rate']:.4f} "
            f"recall={rt['recall']:.4f} tp={int(rt['tp'])} fn={int(rt['fn'])}"
        )
    lines.append(f"  DEV per-cat:     {d['per_category_acc']}")
    lines.append(f"  HOLDOUT per-cat: {h['per_category_acc']}")
    if not r["checks"]["parity_ok"]:
        lines.append("  ERROR: save/load parity check FAILED")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Frozen evaluator for bristle.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    parser.add_argument("--strict", action="store_true", help="Exit nonzero if any budget/guard fails.")
    args = parser.parse_args(argv)
    report = run_eval(strict=args.strict)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(_fmt_report(report))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
