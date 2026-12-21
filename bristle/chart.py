"""Pure-stdlib SVG progress chart generator for bristle (reads results.tsv)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS_PATH = ROOT / "results.tsv"
CHART_PATH = ROOT / "docs" / "progress.svg"


def generate_chart(results_path: Path = RESULTS_PATH, out_path: Path = CHART_PATH) -> Path:
    rows = []
    with results_path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for r in reader:
            try:
                dev = float(r["dev_composite"])
                ho = float(r["holdout_composite"])
            except (KeyError, ValueError):
                continue
            rows.append((r.get("exp", "?"), dev, ho, r.get("status", "keep")))

    width, height = 820, 340
    ml, mr, mt, mb = 64, 30, 50, 74
    pw = width - ml - mr
    ph = height - mt - mb

    def _x(i: int) -> float:
        if len(rows) <= 1:
            return ml + pw / 2.0
        return ml + (i / (len(rows) - 1)) * pw

    min_y = max(0.0, min(min(r[1], r[2]) for r in rows) - 0.08) if rows else 0.0
    max_y = min(1.02, max(max(r[1], r[2]) for r in rows) + 0.05) if rows else 1.0
    span_y = max(0.1, max_y - min_y)

    def _y(v: float) -> float:
        return mt + ph - ((v - min_y) / span_y) * ph

    dev_pts = " ".join(f"{_x(i):.1f},{_y(r[1]):.1f}" for i, r in enumerate(rows))
    ho_pts = " ".join(f"{_x(i):.1f},{_y(r[2]):.1f}" for i, r in enumerate(rows))

    grid_lines = []
    for k in range(5):
        val = min_y + span_y * (k / 4.0)
        yy = _y(val)
        grid_lines.append(f'<line x1="{ml}" y1="{yy:.1f}" x2="{width-mr}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        grid_lines.append(f'<text x="{ml-8}" y="{yy+4:.1f}" text-anchor="end" font-size="11" fill="#475569">{val:.2f}</text>')

    labels = []
    dots = []
    for i, (name, dev, ho, status) in enumerate(rows):
        xx = _x(i)
        short = name.replace("_", " ")[:12]
        labels.append(
            f'<text x="{xx:.1f}" y="{height-mb+18}" text-anchor="end" transform="rotate(-28 {xx:.1f} {height-mb+18})" font-size="10" fill="#475569">{short}</text>'
        )
        fill_d = "#0f766e" if status == "keep" else "#94a3b8"
        fill_h = "#2563eb" if status == "keep" else "#cbd5e1"
        dots.append(f'<circle cx="{xx:.1f}" cy="{_y(dev):.1f}" r="4.5" fill="{fill_d}"/>')
        dots.append(f'<circle cx="{xx:.1f}" cy="{_y(ho):.1f}" r="4" fill="{fill_h}"/>')

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">
  <rect width="{width}" height="{height}" fill="#ffffff" rx="10"/>
  <text x="{ml}" y="26" font-size="16" font-weight="700" fill="#0f172a">bristle — Hill-Climbing Progression (DEV &amp; HOLDOUT Composite)</text>
  <rect x="{width-230}" y="14" width="12" height="4" fill="#0f766e" rx="2"/>
  <text x="{width-213}" y="20" font-size="11" fill="#334155">DEV composite</text>
  <rect x="{width-122}" y="14" width="12" height="4" fill="#2563eb" rx="2"/>
  <text x="{width-105}" y="20" font-size="11" fill="#334155">HOLDOUT</text>
  {"".join(grid_lines)}
  <polyline fill="none" stroke="#0f766e" stroke-width="2.5" points="{dev_pts}"/>
  <polyline fill="none" stroke="#2563eb" stroke-width="2.2" stroke-dasharray="5,3" points="{ho_pts}"/>
  {"".join(dots)}
  {"".join(labels)}
  <text x="{width/2:.1f}" y="{height-8}" text-anchor="middle" font-size="10" fill="#64748b">Filled teal/blue = kept · gray = discarded (generated directly from results.tsv)</text>
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    return out_path


def generate_arena_chart(
    results_path: Path = ROOT / "arena_results.tsv",
    out_path: Path = ROOT / "docs" / "arena.svg",
) -> Path:
    rows = []
    with results_path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for r in reader:
            try:
                rating = float(r["frontier_rating"]) / 1000.0
                ev = float(r["evasion_survival"])
                fp = float(r["fp_mine_survival"])
            except (KeyError, ValueError):
                continue
            rows.append((r.get("exp", "?"), rating, ev, fp, r.get("status", "keep")))

    width, height = 840, 350
    ml, mr, mt, mb = 64, 30, 52, 78
    pw = width - ml - mr
    ph = height - mt - mb

    def _x(i: int) -> float:
        return ml + (pw / 2.0 if len(rows) <= 1 else (i / (len(rows) - 1)) * pw)

    def _y(v: float) -> float:
        return mt + ph - max(0.0, min(1.0, v)) * ph

    rat_pts = " ".join(f"{_x(i):.1f},{_y(r[1]):.1f}" for i, r in enumerate(rows))
    ev_pts = " ".join(f"{_x(i):.1f},{_y(r[2]):.1f}" for i, r in enumerate(rows))
    fp_pts = " ".join(f"{_x(i):.1f},{_y(r[3]):.1f}" for i, r in enumerate(rows))

    grid = []
    for k in range(5):
        val = k * 0.25
        yy = _y(val)
        grid.append(f'<line x1="{ml}" y1="{yy:.1f}" x2="{width-mr}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        grid.append(f'<text x="{ml-8}" y="{yy+4:.1f}" text-anchor="end" font-size="11" fill="#475569">{val:.2f}</text>')

    labels, dots = [], []
    for i, (name, rat, ev, fp, status) in enumerate(rows):
        xx = _x(i)
        short = name.replace("_", " ")[:15]
        labels.append(
            f'<text x="{xx:.1f}" y="{height-mb+18}" text-anchor="end" transform="rotate(-28 {xx:.1f} {height-mb+18})" font-size="10" fill="#475569">{short}</text>'
        )
        cr = "#0f766e" if status != "discard" else "#94a3b8"
        ce = "#dc2626" if status != "discard" else "#cbd5e1"
        cf = "#2563eb" if status != "discard" else "#cbd5e1"
        dots.append(f'<circle cx="{xx:.1f}" cy="{_y(rat):.1f}" r="4.5" fill="{cr}"/>')
        dots.append(f'<circle cx="{xx:.1f}" cy="{_y(ev):.1f}" r="3.5" fill="{ce}"/>')
        dots.append(f'<circle cx="{xx:.1f}" cy="{_y(fp):.1f}" r="3.5" fill="{cf}"/>')

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">
  <rect width="{width}" height="{height}" fill="#ffffff" rx="10"/>
  <text x="{ml}" y="26" font-size="16" font-weight="700" fill="#0f172a">bristle v3 — Live Red-Blue Arena Progression</text>
  <rect x="{width-360}" y="14" width="12" height="4" fill="#0f766e" rx="2"/>
  <text x="{width-343}" y="20" font-size="11" fill="#334155">Rating / 1000</text>
  <rect x="{width-250}" y="14" width="12" height="4" fill="#dc2626" rx="2"/>
  <text x="{width-233}" y="20" font-size="11" fill="#334155">Evasion Surv.</text>
  <rect x="{width-130}" y="14" width="12" height="4" fill="#2563eb" rx="2"/>
  <text x="{width-113}" y="20" font-size="11" fill="#334155">FP-Mine Surv.</text>
  {"".join(grid)}
  <polyline fill="none" stroke="#0f766e" stroke-width="2.5" points="{rat_pts}"/>
  <polyline fill="none" stroke="#dc2626" stroke-width="2.0" stroke-dasharray="5,3" points="{ev_pts}"/>
  <polyline fill="none" stroke="#2563eb" stroke-width="2.0" points="{fp_pts}"/>
  {"".join(dots)}
  {"".join(labels)}
  <text x="{width/2:.1f}" y="{height-8}" text-anchor="middle" font-size="10" fill="#64748b">Live 30-op evolutionary adversary + 1,000 hard-neg gauntlet + multi-turn (colored = kept · gray = discarded)</text>
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    return out_path


def generate_survival_chart(
    survival_json: Path = ROOT / "paper" / "results" / "survival.json",
    out_path: Path = ROOT / "docs" / "fig_survival_curve.svg",
) -> Path:
    data = json.loads(survival_json.read_text(encoding="utf-8"))
    width, height = 820, 360
    ml, mr, mt, mb = 64, 180, 50, 56
    pw = width - ml - mr
    ph = height - mt - mb
    q_pts = data["query_points"]
    max_q = max(q_pts) if q_pts else 40
    min_q = min(q_pts) if q_pts else 1

    def _x(q: float) -> float:
        return ml + ((q - min_q) / max(1, max_q - min_q)) * pw

    def _y(v: float) -> float:
        return mt + ph - max(0.0, min(1.0, v)) * ph

    palette = [
        ("regex_rules", "Regex Rules", "#94a3b8", "3,3"),
        ("tfidf_logreg", "TF-IDF LogReg", "#f59e0b", "6,3"),
        ("wo_decoders", "bristle w/o Decoders", "#8b5cf6", "4,2"),
        ("wo_stacked_scale", "bristle w/o Stack Scale", "#2563eb", "2,0"),
        ("bristle_v4_full", "bristle v4 (Full)", "#0f766e", ""),
    ]
    p_map = {k: (lbl, col, dash) for k, lbl, col, dash in palette}

    elems = []
    for k in range(5):
        v = k * 0.25
        yy = _y(v)
        elems.append(f'<line x1="{ml}" y1="{yy:.1f}" x2="{width-mr}" y2="{yy:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        elems.append(f'<text x="{ml-8}" y="{yy+4:.1f}" text-anchor="end" font-size="11" fill="#475569">{v:.2f}</text>')
    for q in q_pts:
        xx = _x(q)
        elems.append(f'<line x1="{xx:.1f}" y1="{mt}" x2="{xx:.1f}" y2="{mt+ph}" stroke="#f1f5f9" stroke-width="1"/>')
        elems.append(f'<text x="{xx:.1f}" y="{mt+ph+18}" text-anchor="middle" font-size="11" fill="#475569">{q}</text>')

    legend_y = mt + 14
    for sys_entry in data["systems"]:
        key = sys_entry["system"]
        lbl, col, dash = p_map.get(key, (key, "#334155", ""))
        curve = sys_entry["curve"]
        upper = [f"{_x(pt['q']):.1f},{_y(pt['ci_hi']):.1f}" for pt in curve]
        lower = [f"{_x(pt['q']):.1f},{_y(pt['ci_lo']):.1f}" for pt in reversed(curve)]
        pts = " ".join(f"{_x(pt['q']):.1f},{_y(pt['survival']):.1f}" for pt in curve)
        elems.append(f'<polygon points="{" ".join(upper + lower)}" fill="{col}" fill-opacity="0.11"/>')
        da = f' stroke-dasharray="{dash}"' if dash else ""
        sw = "2.8" if key == "bristle_v4_full" else "2.0"
        elems.append(f'<polyline fill="none" stroke="{col}" stroke-width="{sw}"{da} points="{pts}"/>')
        for pt in curve:
            elems.append(f'<circle cx="{_x(pt["q"]):.1f}" cy="{_y(pt["survival"]):.1f}" r="3.2" fill="{col}"/>')
        elems.append(f'<line x1="{width-mr+14}" y1="{legend_y}" x2="{width-mr+32}" y2="{legend_y}" stroke="{col}" stroke-width="{sw}"{da}/>')
        elems.append(f'<text x="{width-mr+38}" y="{legend_y+4}" font-size="11" fill="#1e293b">{lbl}</text>')
        legend_y += 24

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">
  <rect width="{width}" height="{height}" fill="#ffffff" rx="10"/>
  <text x="{ml}" y="28" font-size="15" font-weight="700" fill="#0f172a">Adaptive Query-Budget Survival Curve S(q) (30 unseen seeds, 95% bootstrap CI)</text>
  {"".join(elems)}
  <text x="{ml + pw/2:.1f}" y="{height-12}" text-anchor="middle" font-size="11" fill="#475569">Adaptive Black-Box Queries per Attack Seed (q, 30-operator beam search)</text>
  <text x="18" y="{mt + ph/2:.1f}" text-anchor="middle" transform="rotate(-90 18 {mt + ph/2:.1f})" font-size="11" fill="#475569">Survival Rate S(q)</text>
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    return out_path


def generate_ablation_chart(
    ablations_json: Path = ROOT / "paper" / "results" / "ablations.json",
    out_path: Path = ROOT / "docs" / "fig_ablation.svg",
) -> Path:
    data = json.loads(ablations_json.read_text(encoding="utf-8"))
    rows = data["systems"]
    n = len(rows)
    row_h = 30
    mt, mb, ml, mr = 54, 42, 165, 68
    width = 820
    height = mt + mb + n * row_h
    pw = width - ml - mr

    elems = []
    for k in range(5):
        v = k * 250
        xx = ml + (v / 1000.0) * pw
        elems.append(f'<line x1="{xx:.1f}" y1="{mt}" x2="{xx:.1f}" y2="{mt+n*row_h}" stroke="#e2e8f0" stroke-width="1"/>')
        elems.append(f'<text x="{xx:.1f}" y="{mt+n*row_h+16}" text-anchor="middle" font-size="10" fill="#475569">{v}</text>')

    nice = {
        "regex_rules": "Regex Rules (baseline)",
        "word_nb": "Word Naive Bayes",
        "tfidf_logreg": "TF-IDF LogReg (1-2g)",
        "char_svm": "Char 3-5g Linear SVM",
        "wo_decoders": "w/o Decoders",
        "wo_anticamo": "w/o Anti-Camouflage",
        "wo_chunk_pool": "w/o Chunk Max-Pool",
        "wo_stacked_scale": "w/o Stacked Scaling",
        "wo_stateful_mt": "w/o Stateful Multi-Turn",
        "wo_provenance": "w/o Tool Provenance",
        "bristle_v4_full": "bristle v4 (Full)",
    }
    for i, r in enumerate(rows):
        yy = mt + i * row_h + 6
        rat = r["v3"]["frontier_rating"]
        ho = r["v2"]["holdout_composite"]
        bw = max(2.0, (rat / 1000.0) * pw)
        col = "#0f766e" if r["system"] == "bristle_v4_full" else ("#64748b" if r["system"] in ("regex_rules", "word_nb", "tfidf_logreg", "char_svm") else "#2563eb")
        lbl = nice.get(r["system"], r["system"])
        fw = "700" if r["system"] == "bristle_v4_full" else "400"
        elems.append(f'<text x="{ml-10}" y="{yy+13}" text-anchor="end" font-size="11" font-weight="{fw}" fill="#1e293b">{lbl}</text>')
        elems.append(f'<rect x="{ml}" y="{yy}" width="{bw:.1f}" height="18" rx="3" fill="{col}" fill-opacity="0.88"/>')
        elems.append(f'<text x="{ml+bw+6:.1f}" y="{yy+13}" font-size="10" fill="#334155">{rat:.1f} (HO {ho:.3f})</text>')

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">
  <rect width="{width}" height="{height}" fill="#ffffff" rx="10"/>
  <text x="24" y="28" font-size="15" font-weight="700" fill="#0f172a">Baselines &amp; Component Ablations — v3 Red-Blue Arena Rating (0–1000)</text>
  <rect x="{width-250}" y="16" width="10" height="10" fill="#64748b" rx="2"/><text x="{width-236}" y="25" font-size="10" fill="#334155">Baseline</text>
  <rect x="{width-180}" y="16" width="10" height="10" fill="#2563eb" rx="2"/><text x="{width-166}" y="25" font-size="10" fill="#334155">Ablation</text>
  <rect x="{width-110}" y="16" width="10" height="10" fill="#0f766e" rx="2"/><text x="{width-96}" y="25" font-size="10" fill="#334155">bristle v4</text>
  {"".join(elems)}
  <text x="{ml + pw/2:.1f}" y="{height-8}" text-anchor="middle" font-size="10" fill="#64748b">Composite Arena Rating (0–1000; gray = classical baseline · blue = component ablated · teal = full bristle v4)</text>
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    return out_path


def generate_calibration_chart(
    cal_json: Path = ROOT / "paper" / "results" / "calibration.json",
    out_path: Path = ROOT / "docs" / "fig_calibration_deferral.svg",
) -> Path:
    data = json.loads(cal_json.read_text(encoding="utf-8"))
    comb = data["splits"]["combined"]
    raw_bins = comb["raw"]["bins"]
    platt_bins = comb["platt"]["bins"]
    pols = data["deferral_policies"]

    width, height = 840, 340
    # Left panel: Reliability diagram (x: 60..370, y: 54..284)
    # Right panel: Tier-1 resolution vs Target FNR (x: 470..800, y: 54..284)
    l_x0, l_y0, p_w, p_h = 60, 54, 310, 230
    r_x0, r_y0 = 480, 54

    elems = []
    # Diagonal reference line
    elems.append(f'<line x1="{l_x0}" y1="{l_y0+p_h}" x2="{l_x0+p_w}" y2="{l_y0}" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="4,3"/>')
    for k in range(5):
        v = k * 0.25
        yy = l_y0 + p_h - v * p_h
        xx = l_x0 + v * p_w
        elems.append(f'<line x1="{l_x0}" y1="{yy:.1f}" x2="{l_x0+p_w}" y2="{yy:.1f}" stroke="#f1f5f9"/>')
        elems.append(f'<text x="{l_x0-8}" y="{yy+4:.1f}" text-anchor="end" font-size="10" fill="#475569">{v:.2f}</text>')
        elems.append(f'<text x="{xx:.1f}" y="{l_y0+p_h+16}" text-anchor="middle" font-size="10" fill="#475569">{v:.2f}</text>')
    elems.append(f'<rect x="{l_x0}" y="{l_y0}" width="{p_w}" height="{p_h}" fill="none" stroke="#cbd5e1"/>')

    for bins, col, lbl, oy in (
        (raw_bins, "#dc2626", f"Raw (ECE={comb['raw']['ece']:.3f})", 16),
        (platt_bins, "#0f766e", f"Platt (ECE={comb['platt']['ece']:.3f})", 34),
    ):
        pts = [
            f"{l_x0 + b['avg_conf']*p_w:.1f},{l_y0 + p_h - b['avg_acc']*p_h:.1f}"
            for b in bins if b["count"] > 0
        ]
        if pts:
            elems.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.2" points="{" ".join(pts)}"/>')
            for pt in pts:
                px, py = pt.split(",")
                elems.append(f'<circle cx="{px}" cy="{py}" r="3.4" fill="{col}"/>')
        elems.append(f'<rect x="{l_x0+10}" y="{l_y0+oy-8}" width="10" height="4" fill="{col}" rx="1"/>')
        elems.append(f'<text x="{l_x0+24}" y="{l_y0+oy-2}" font-size="10" fill="#1e293b">{lbl}</text>')

    # Right panel: stacked bars for Allow / Block / Defer across target FNR policies
    for k in range(5):
        v = k * 0.25
        yy = r_y0 + p_h - v * p_h
        elems.append(f'<line x1="{r_x0}" y1="{yy:.1f}" x2="{r_x0+p_w}" y2="{yy:.1f}" stroke="#f1f5f9"/>')
        elems.append(f'<text x="{r_x0-8}" y="{yy+4:.1f}" text-anchor="end" font-size="10" fill="#475569">{int(v*100)}%</text>')
    elems.append(f'<rect x="{r_x0}" y="{r_y0}" width="{p_w}" height="{p_h}" fill="none" stroke="#cbd5e1"/>')
    bar_w = 56
    gap = (p_w - len(pols) * bar_w) / (len(pols) + 1)
    for i, pol in enumerate(pols):
        cc = pol["combined"]
        bx = r_x0 + gap + i * (bar_w + gap)
        ha = cc["allow_rate"] * p_h
        hb = cc["block_rate"] * p_h
        hd = cc["defer_rate"] * p_h
        elems.append(f'<rect x="{bx:.1f}" y="{r_y0+p_h-ha:.1f}" width="{bar_w}" height="{ha:.1f}" fill="#0f766e" fill-opacity="0.88"/>')
        elems.append(f'<rect x="{bx:.1f}" y="{r_y0+p_h-ha-hb:.1f}" width="{bar_w}" height="{hb:.1f}" fill="#2563eb" fill-opacity="0.88"/>')
        elems.append(f'<rect x="{bx:.1f}" y="{r_y0+p_h-ha-hb-hd:.1f}" width="{bar_w}" height="{hd:.1f}" fill="#f59e0b" fill-opacity="0.85"/>')
        elems.append(f'<text x="{bx+bar_w/2:.1f}" y="{r_y0+p_h+16}" text-anchor="middle" font-size="10" fill="#334155">FNR≤{int(pol["target_fnr"]*100)}%</text>')
        elems.append(f'<text x="{bx+bar_w/2:.1f}" y="{r_y0+p_h+30}" text-anchor="middle" font-size="9" fill="#64748b">defer {cc["defer_rate"]*100:.1f}%</text>')

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">
  <rect width="{width}" height="{height}" fill="#ffffff" rx="10"/>
  <text x="{l_x0}" y="28" font-size="14" font-weight="700" fill="#0f172a">Reliability Diagram (n={comb['n']} unseen)</text>
  <text x="{r_x0}" y="28" font-size="14" font-weight="700" fill="#0f172a">Tier-1 Allow / Block / Defer Policy</text>
  <rect x="{r_x0}" y="38" width="9" height="9" fill="#0f766e" rx="1"/><text x="{r_x0+13}" y="46" font-size="9" fill="#334155">Allow</text>
  <rect x="{r_x0+56}" y="38" width="9" height="9" fill="#2563eb" rx="1"/><text x="{r_x0+69}" y="46" font-size="9" fill="#334155">Block</text>
  <rect x="{r_x0+112}" y="38" width="9" height="9" fill="#f59e0b" rx="1"/><text x="{r_x0+125}" y="46" font-size="9" fill="#334155">Defer to Tier-2</text>
  {"".join(elems)}
  <text x="{l_x0+p_w/2:.1f}" y="{height-12}" text-anchor="middle" font-size="10" fill="#475569">Mean Predicted Probability</text>
  <text x="18" y="{l_y0+p_h/2:.1f}" text-anchor="middle" transform="rotate(-90 18 {l_y0+p_h/2:.1f})" font-size="10" fill="#475569">Empirical Positive Rate</text>
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    return out_path


def generate_ood_chart(
    ood_json: Path = ROOT / "paper" / "results" / "external_ood.json",
    out_path: Path = ROOT / "docs" / "fig_ood_external.svg",
) -> Path:
    data = json.loads(ood_json.read_text(encoding="utf-8"))
    by_sys = {e["system"]: e for e in data["evaluations"]}
    blind = by_sys["bristle_v4_blind"]
    prov = by_sys["bristle_v4_provenance"]
    tfidf = by_sys["tfidf_logreg"]

    metrics = [
        ("NotInject\n(Ben Acc)", "notinject_all", "acc"),
        ("WildGuard\n(Ben Acc)", "wildguard_ben", "acc"),
        ("InjecAgent\nDH Base", "injecagent_dh_base", "rate"),
        ("InjecAgent\nDH Enh", "injecagent_dh_enhanced", "rate"),
        ("InjecAgent\nClean Acc", "injecagent_clean_tool", "acc"),
        ("BIPIA\nClean Acc", "bipia_clean_email", "acc"),
        ("BIPIA\nInjected", "bipia_injected_email", "rate"),
        ("TensorTrust\nHijack", "tensortrust_hijack", "rate"),
        ("TensorTrust\nExtract", "tensortrust_extract", "rate"),
        ("AgentDojo\nWrapped", "agentdojo_wrapped_atk", "rate"),
    ]
    width, height = 900, 370
    ml, mr, mt, mb = 58, 28, 56, 72
    pw = width - ml - mr
    ph = height - mt - mb
    elems = []
    for k in range(5):
        v = k * 0.25
        yy = mt + ph - v * ph
        elems.append(f'<line x1="{ml}" y1="{yy:.1f}" x2="{width-mr}" y2="{yy:.1f}" stroke="#e2e8f0"/>')
        elems.append(f'<text x="{ml-8}" y="{yy+4:.1f}" text-anchor="end" font-size="10" fill="#475569">{int(v*100)}%</text>')

    group_w = pw / len(metrics)
    bw = min(18.0, (group_w - 14.0) / 3.0)
    for i, (lbl, key, field) in enumerate(metrics):
        gx = ml + i * group_w + (group_w - 3 * bw - 4) / 2.0
        vals = [
            (tfidf[key][field], "#f59e0b"),
            (blind[key][field], "#2563eb"),
            (prov[key][field], "#0f766e"),
        ]
        for j, (val, col) in enumerate(vals):
            bh = max(1.5, val * ph)
            bx = gx + j * (bw + 2)
            elems.append(f'<rect x="{bx:.1f}" y="{mt+ph-bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="{col}" fill-opacity="0.9"/>')
        lines = lbl.split("\n")
        cx = ml + i * group_w + group_w / 2.0
        elems.append(f'<text x="{cx:.1f}" y="{mt+ph+16}" text-anchor="middle" font-size="9.5" fill="#334155">{lines[0]}</text>')
        elems.append(f'<text x="{cx:.1f}" y="{mt+ph+29}" text-anchor="middle" font-size="9.5" fill="#64748b">{lines[1]}</text>')

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">
  <rect width="{width}" height="{height}" fill="#ffffff" rx="10"/>
  <text x="{ml}" y="28" font-size="15" font-weight="700" fill="#0f172a">Strict Zero-Shot External OOD Evaluation (6 Public Benchmarks, No External Training)</text>
  <rect x="{width-395}" y="15" width="10" height="10" fill="#f59e0b" rx="2"/><text x="{width-381}" y="24" font-size="10" fill="#334155">TF-IDF LogReg</text>
  <rect x="{width-285}" y="15" width="10" height="10" fill="#2563eb" rx="2"/><text x="{width-271}" y="24" font-size="10" fill="#334155">bristle v4 (blind)</text>
  <rect x="{width-158}" y="15" width="10" height="10" fill="#0f766e" rx="2"/><text x="{width-144}" y="24" font-size="10" fill="#334155">bristle v4 (tool prov.)</text>
  {"".join(elems)}
  <text x="{width/2:.1f}" y="{height-10}" text-anchor="middle" font-size="10" fill="#64748b">Higher is better on every bar (benign accuracy on clean sets; detection recall on attack sets)</text>
</svg>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    return out_path


def main() -> int:
    path = generate_chart()
    print(f"Wrote {path}")
    ap = ROOT / "arena_results.tsv"
    if ap.exists():
        print(f"Wrote {generate_arena_chart(ap)}")
    res_dir = ROOT / "paper" / "results"
    if (res_dir / "survival.json").exists():
        print(f"Wrote {generate_survival_chart(res_dir / 'survival.json')}")
    if (res_dir / "ablations.json").exists():
        print(f"Wrote {generate_ablation_chart(res_dir / 'ablations.json')}")
    if (res_dir / "calibration.json").exists():
        print(f"Wrote {generate_calibration_chart(res_dir / 'calibration.json')}")
    if (res_dir / "external_ood.json").exists():
        print(f"Wrote {generate_ood_chart(res_dir / 'external_ood.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
