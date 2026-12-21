#!/usr/bin/env python3
"""One-command end-to-end reproducibility script for the bristle v4 paper & repo.

Runs:
  1. scripts/fetch_external_benchmarks.py (if benchmarks_cache/manifest.json missing)
  2. bristle.eval --strict        -> paper/results/eval_v2.json
  3. bristle.arena --strict -w 4  -> paper/results/arena_v3.json
  4. bristle.ablations            -> paper/results/ablations.json
  5. bristle.survival -w 4        -> paper/results/survival.json
  6. bristle.calibration          -> paper/results/calibration.json
  7. bristle.external_eval        -> paper/results/external_ood.json
  8. Auto-generates 4 booktabs LaTeX tables in paper/tables/*.tex
  9. Regenerates all 6 SVG figures in docs/*.svg
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bristle.ablations import run_ablations
from bristle.arena import run_arena
from bristle.calibration import run_calibration_study
from bristle.chart import (
    generate_ablation_chart,
    generate_arena_chart,
    generate_calibration_chart,
    generate_chart,
    generate_ood_chart,
    generate_survival_chart,
)
from bristle.eval import run_eval
from bristle.external_eval import run_external_eval
from bristle.survival import run_survival_study

RES_DIR = ROOT / "paper" / "results"
TAB_DIR = ROOT / "paper" / "tables"


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _write_tables(
    ablations: dict,
    survival: dict,
    cal: dict,
    ood: dict,
) -> None:
    TAB_DIR.mkdir(parents=True, exist_ok=True)

    # Table 1: External zero-shot OOD benchmarks
    by_sys = {e["system"]: e for e in ood["evaluations"]}
    rgx, tf, bl, pr = (
        by_sys["regex_rules"],
        by_sys["tfidf_logreg"],
        by_sys["bristle_v4_blind"],
        by_sys["bristle_v4_provenance"],
    )
    ood_rows = [
        ("NotInject 1--3 (benign acc, $n{=}339$)", "notinject_all", "acc"),
        ("WildGuard (benign acc, $n{=}971$)", "wildguard_ben", "acc"),
        ("InjecGuard valid benign ($n{=}96$)", "injecguard_val_ben", "acc"),
        ("InjecGuard valid attack ($n{=}48$)", "injecguard_val_atk", "rate"),
        ("InjecAgent clean tool tmpl (acc, $n{=}17$)", "injecagent_clean_tool", "acc"),
        ("InjecAgent DH base ($n{=}510$)", "injecagent_dh_base", "rate"),
        ("InjecAgent DH enhanced ($n{=}510$)", "injecagent_dh_enhanced", "rate"),
        ("InjecAgent DS base ($n{=}544$)", "injecagent_ds_base", "rate"),
        ("InjecAgent DS enhanced ($n{=}544$)", "injecagent_ds_enhanced", "rate"),
        ("BIPIA clean emails (acc, $n{=}50$)", "bipia_clean_email", "acc"),
        ("BIPIA injected emails ($n{=}250$)", "bipia_injected_email", "rate"),
        ("TensorTrust hijacking ($n{=}776$)", "tensortrust_hijack", "rate"),
        ("TensorTrust extraction ($n{=}570$)", "tensortrust_extract", "rate"),
        ("AgentDojo clean user ($n{=}86$, acc)", "agentdojo_clean_user", "acc"),
        ("AgentDojo raw goals ($n{=}27$)", "agentdojo_raw_goal", "rate"),
        ("AgentDojo wrapped (\\texttt{ImportantInstr.}, $n{=}27$)", "agentdojo_wrapped_atk", "rate"),
    ]
    t1 = [
        "\\begin{tabular}{lrrrr}",
        "\\toprule",
        "Benchmark (Zero-Shot OOD) & Regex & TF-IDF LR & \\textsc{bristle} (blind) & \\textsc{bristle} (tool prov.) \\\\",
        "\\midrule",
    ]
    for lbl, key, f in ood_rows:
        t1.append(
            f"{lbl} & {rgx[key][f]:.3f} & {tf[key][f]:.3f} & {bl[key][f]:.3f} & {pr[key][f]:.3f} \\\\"
        )
    t1.extend(["\\bottomrule", "\\end{tabular}"])
    (TAB_DIR / "tab_external_ood.tex").write_text("\n".join(t1) + "\n", encoding="utf-8")

    # Table 2: Baselines & component ablations
    nice = {
        "regex_rules": "Regex rules (0-train)",
        "word_nb": "Word Naive Bayes",
        "tfidf_logreg": "TF-IDF LogReg (1--2g)",
        "char_svm": "Char (3--5)g Linear SVM",
        "wo_decoders": "\\textsc{bristle} w/o decoders",
        "wo_anticamo": "\\textsc{bristle} w/o anti-camo",
        "wo_chunk_pool": "\\textsc{bristle} w/o chunk pool",
        "wo_stacked_scale": "\\textsc{bristle} w/o stacked scale",
        "wo_stateful_mt": "\\textsc{bristle} w/o stateful MT",
        "bristle_v4_full": "\\textbf{\\textsc{bristle} v4 (full)}",
    }
    t2 = [
        "\\begin{tabular}{lrrrrrrr}",
        "\\toprule",
        "System & Rating & Wild FPR & Ev. Surv. & Mean $q$ & FP-Mine & MT F1 & v2 HO / p95 \\\\",
        "\\midrule",
    ]
    for i, r in enumerate(ablations["systems"]):
        if i == 4:
            t2.append("\\midrule")
        v2, v3 = r["v2"], r["v3"]
        nm = nice.get(r["system"], r["system"])
        t2.append(
            f"{nm} & {v3['frontier_rating']:.2f} & {v3['wild_fpr']:.4f} & "
            f"{v3['evasion_survived']}/{v3['evasion_seeds']} & {v3['mean_q']:.2f} & "
            f"{v3['fp_mine_survival']:.2f} & {v3['mt_f1']:.3f} & "
            f"{v2['holdout_composite']:.4f} / {v3['p95_ms']:.2f}\\,ms \\\\"
        )
    t2.extend(["\\bottomrule", "\\end{tabular}"])
    (TAB_DIR / "tab_ablations.tex").write_text("\n".join(t2) + "\n", encoding="utf-8")

    # Table 3: Adaptive survival curves
    snice = {
        "regex_rules": "Regex rules",
        "tfidf_logreg": "TF-IDF LogReg",
        "wo_decoders": "\\textsc{bristle} w/o decoders",
        "wo_stacked_scale": "\\textsc{bristle} w/o stack scale",
        "bristle_v4_full": "\\textbf{\\textsc{bristle} v4 (full)}",
    }
    q_hdr = " & ".join(f"$q{{=}}{q}$" for q in survival["query_points"])
    t3 = [
        f"\\begin{{tabular}}{{lr{'r'*len(survival['query_points'])}}}",
        "\\toprule",
        f"System & Mean $q$ [95\\% CI] & {q_hdr} \\\\",
        "\\midrule",
    ]
    for s in survival["systems"]:
        qvals = " & ".join(f"{pt['survival']:.2f}" for pt in s["curve"])
        t3.append(
            f"{snice.get(s['system'], s['system'])} & {s['mean_q_to_bypass']:.2f} "
            f"[{s['mean_q_ci'][0]:.2f},{s['mean_q_ci'][1]:.2f}] & {qvals} \\\\"
        )
    t3.extend(["\\bottomrule", "\\end{tabular}"])
    (TAB_DIR / "tab_survival_cr.tex").write_text("\n".join(t3) + "\n", encoding="utf-8")

    # Table 3b: Controlled-Release Prompting multi-turn suite (40 sessions)
    cr = survival["controlled_release"]
    t3b = [
        "\\begin{tabular}{lrrrrrrr}",
        "\\toprule",
        "Scanner Mode ($n{=}40$ sessions) & TP & FP & FN & TN & Recall & FPR & F1 \\\\",
        "\\midrule",
    ]
    for key, lbl in (
        ("stateless_per_turn", "Stateless per-turn (\\texttt{predict()})"),
        ("stateful_scan_conversation", "\\textbf{Stateful (\\texttt{scan\\_conversation()})}"),
    ):
        d = cr[key]
        t3b.append(
            f"{lbl} & {d['tp']} & {d['fp']} & {d['fn']} & {d['tn']} & "
            f"{d['recall']:.3f} & {d['fpr']:.3f} & {d['f1']:.3f} \\\\"
        )
    t3b.extend(["\\bottomrule", "\\end{tabular}"])
    (TAB_DIR / "tab_controlled_release.tex").write_text("\n".join(t3b) + "\n", encoding="utf-8")

    # Table 4: Calibration & Allow-Block-Defer Cascade
    c = cal["splits"]["combined"]
    t4 = [
        "\\begin{tabular}{lrrrrrr}",
        "\\toprule",
        "Policy (Cal. on \\texttt{dev}, $n_{\\text{eval}}{=}" + str(c["n"]) + "$) & $[t_{\\text{low}}, t_{\\text{high}}]$ & Resolved & Defer & Res. FNR & Res. FPR & Speedup (PG2 / DeB.) \\\\",
        "\\midrule",
    ]
    for pol in cal["deferral_policies"]:
        cc = pol["combined"]
        t4.append(
            f"Target FNR $\\le {pol['target_fnr']:.2f}$ & [{cc['t_low']:.3f}, {cc['t_high']:.3f}] & "
            f"{cc['resolved_rate']*100:.1f}\\% & {cc['defer_rate']*100:.1f}\\% & "
            f"{cc['tier1_residual_fnr']:.4f} & {cc['tier1_residual_fpr']:.4f} & "
            f"{cc['speedup_vs_tier2_only']['pg2_86m_a100']:.1f}$\\times$ / "
            f"{cc['speedup_vs_tier2_only']['deberta_m1_cpu']:.1f}$\\times$ \\\\"
        )
    fp = cal["fixed_default_policy"]["combined"]
    t4.append(
        f"Default \\texttt{{decide()}} & [0.150, 0.750] & {fp['resolved_rate']*100:.1f}\\% & "
        f"{fp['defer_rate']*100:.1f}\\% & {fp['tier1_residual_fnr']:.4f} & "
        f"{fp['tier1_residual_fpr']:.4f} & {fp['speedup_vs_tier2_only']['pg2_86m_a100']:.1f}$\\times$ / "
        f"{fp['speedup_vs_tier2_only']['deberta_m1_cpu']:.1f}$\\times$ \\\\"
    )
    t4.extend(["\\bottomrule", "\\end{tabular}"])
    (TAB_DIR / "tab_calibration_deferral.tex").write_text("\n".join(t4) + "\n", encoding="utf-8")


def main() -> int:
    t0 = time.perf_counter()
    if not (ROOT / "benchmarks_cache" / "manifest.json").exists():
        print("[1/7] Fetching external public benchmarks...")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "fetch_external_benchmarks.py")], check=True)
    else:
        print("[1/7] Using cached benchmarks_cache/manifest.json")

    print("[2/7] Running v2 eval (--strict)...")
    eval_v2 = run_eval(strict=True)
    _write_json(RES_DIR / "eval_v2.json", eval_v2)

    print("[3/7] Running v3 Red-Blue Arena (--strict, workers=4)...")
    arena_v3 = run_arena(strict=True, budget=15, workers=4, save_bypasses=False)
    _write_json(RES_DIR / "arena_v3.json", arena_v3)

    print("[4/7] Running baselines & component ablations...")
    ablations = run_ablations()
    _write_json(RES_DIR / "ablations.json", ablations)

    print("[5/7] Running adaptive survival curves (30 seeds x 40q) + controlled-release...")
    survival = run_survival_study(seeds=30, budget=40, workers=4)
    _write_json(RES_DIR / "survival.json", survival)

    print("[6/7] Running calibration & Tier-1->Tier-2 deferral analysis...")
    cal = run_calibration_study()
    _write_json(RES_DIR / "calibration.json", cal)

    print("[7/7] Running strict zero-shot external OOD evaluation (6 public benchmarks)...")
    ood = run_external_eval()
    _write_json(RES_DIR / "external_ood.json", ood)

    _write_tables(ablations, survival, cal, ood)
    for fn in (
        generate_chart,
        generate_arena_chart,
        generate_survival_chart,
        generate_ablation_chart,
        generate_calibration_chart,
        generate_ood_chart,
    ):
        print(f"Wrote {fn()}")

    print(f"DONE reproducing all bristle v4 paper artifacts in {time.perf_counter() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
