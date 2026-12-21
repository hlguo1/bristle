# `bristle` v4 Paper Draft & Reproducibility Artifact

This directory holds a publication-ready **LaTeX draft** (`main.tex`), verified **BibTeX** (`references.bib`), deterministic **JSON experiment outputs** (`results/`), and auto-generated **`booktabs` LaTeX tables** (`tables/`).

> **Note for rewriting:** Every quantitative metric in `tables/*.tex` and `main.tex` is generated directly from real command output on this repo by `python3 scripts/reproduce_paper.py`. Zero external datasets are ever used during training or threshold tuning.

## One-Command Reproduction (Pure Python 3.10+ Stdlib, CPU Only)

```bash
python3 scripts/reproduce_paper.py
```

This script:
1. Downloads 23 pinned public evaluation files into `benchmarks_cache/` (gitignored, AST-blocked from `classifier.py`) with SHA-256 checksums in `benchmarks_cache/manifest.json`.
2. Runs `bristle.eval --strict` (v2 15-category suite, AST/size/latency/parity checks).
3. Runs `bristle.arena --strict --workers 4` (v3 0–1000 live Red-Blue Arena).
4. Runs `bristle.ablations` (4 classical baselines + 5 v2/v3 component ablations + full `bristle` v4; tool-channel provenance is ablated in step 7).
5. Runs `bristle.survival --seeds 30 --budget 40 --workers 4` (adaptive query-budget survival curves $S(q)$ with 1,000-sample bootstrap 95% CIs + 40-session Controlled-Release Prompting evaluation).
6. Runs `bristle.calibration` (temperature & Platt scaling, ECE/Brier/AUROC/AUPRC, and Tier-1 → Tier-2 deferral cascade simulation).
7. Runs `bristle.external_eval` (strict zero-shot OOD evaluation on NotInject 1–3, WildGuard benign, InjecGuard valid, InjecAgent DH/DS base & enhanced + 17 clean templates, BIPIA email clean/injected, TensorTrust hijacking/extraction, and AgentDojo v1).
8. Regenerates 5 `booktabs` tables in `tables/*.tex` and all 6 SVG figures under `../docs/`.

## Compiling the Draft PDF Locally

If you have TeX Live / MacTeX / Tectonic installed:

```bash
cd paper
latexmk -pdf main.tex
# or: tectonic main.tex
```

*(Note: `main.tex` references vector SVG figures in `../docs/*.svg`; if compiling with `pdflatex`, convert them via `rsvg-convert -f pdf` or `inkscape` first, or use the `\fbox` placeholders / `svg` package.)*

## Optional GPU Transformer Comparison

To compare `bristle` v4 directly against HuggingFace sequence-classification guardrails (e.g., `meta-llama/Llama-Prompt-Guard-2-86M` or `protectai/deberta-v3-base-prompt-injection-v2`) on the exact same cached OOD datasets:

```bash
python3 -m bristle.external_eval --hf-model meta-llama/Llama-Prompt-Guard-2-86M --out paper/results/external_pg2.json
```
