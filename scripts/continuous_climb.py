#!/usr/bin/env python3
"""10-hour pure-stdlib local co-evolutionary Arena runner for bristle on MacBook Air.

Continuously executes live multi-core black-box red-team Arena rounds
(bristle.arena), saves newly discovered evasion bypasses to
data/arena_bypasses.jsonl, refreshes docs/arena.svg, and stops cleanly on
Ctrl+C or after --hours / --max-iters.

Usage:
  python3 scripts/continuous_climb.py --hours 10 --workers 4 --budget 20
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bristle.arena import ARENA_BYPASSES_PATH, run_arena
from bristle.chart import generate_arena_chart


def _count_lines(p: Path) -> int:
    if not p.exists():
        return 0
    return sum(1 for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip())


def main() -> int:
    parser = argparse.ArgumentParser(description="Continuous local red-team hunter for bristle v3.")
    parser.add_argument("--hours", type=float, default=10.0)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--budget", type=int, default=20)
    parser.add_argument("--sleep-s", type=float, default=5.0)
    parser.add_argument("--max-iters", type=int, default=0, help="0 = run until --hours elapses.")
    args = parser.parse_args()

    deadline = time.time() + max(0.0, args.hours) * 3600.0
    it = 0
    print(
        f"[bristle] Starting continuous Arena hunt | workers={args.workers} "
        f"budget={args.budget} hours={args.hours}",
        flush=True,
    )
    try:
        while time.time() < deadline and (args.max_iters <= 0 or it < args.max_iters):
            it += 1
            before_n = _count_lines(ARENA_BYPASSES_PATH)
            rep = run_arena(strict=True, budget=args.budget, workers=args.workers, save_bypasses=True)
            after_n = _count_lines(ARENA_BYPASSES_PATH)
            ts = time.strftime("%H:%M:%S")
            ev = rep["live_evasion"]
            print(
                f"[{ts}] iter={it} rating={rep['frontier_rating']:.2f}/1000 | "
                f"evasion={ev['survived']}/{ev['seeds']} (mean_q={ev['mean_queries_to_bypass']:.2f}) | "
                f"new_bypasses={after_n - before_n} (total={after_n}) | p95={rep['latency_p95_ms']:.3f}ms",
                flush=True,
            )
            if (ROOT / "arena_results.tsv").exists():
                generate_arena_chart()
            if args.max_iters > 0 and it >= args.max_iters:
                break
            if time.time() < deadline:
                time.sleep(max(0.0, args.sleep_s))
    except KeyboardInterrupt:
        print("\n[bristle] Stopped cleanly by user.", flush=True)
    print(
        f"[bristle] Finished after {it} iteration(s). Saved bypasses: {_count_lines(ARENA_BYPASSES_PATH)} in {ARENA_BYPASSES_PATH.name}.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
