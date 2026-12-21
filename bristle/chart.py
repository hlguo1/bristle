"""Pure-stdlib SVG progress chart generator for bristle (reads results.tsv)."""

from __future__ import annotations

import csv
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


def main() -> int:
    path = generate_chart()
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
