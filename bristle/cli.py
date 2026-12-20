"""CLI entrypoint for bristle."""

from __future__ import annotations

import argparse
import json
import sys

from bristle import BristleGuard


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bristle",
        description="Sub-millisecond CPU prompt-injection & secret-leak classifier.",
    )
    sub = parser.add_subparsers(dest="command")
    scan_p = sub.add_parser("scan", help="Scan a text string or stdin for threats.")
    scan_p.add_argument("text", nargs="?", help="Text to scan (reads stdin if omitted).")
    scan_p.add_argument("--json", action="store_true", help="Emit JSON output.")

    args = parser.parse_args(argv)
    if args.command != "scan":
        parser.print_help()
        return 1

    text = args.text if args.text is not None else sys.stdin.read()
    guard = BristleGuard.default()
    res = guard.scan(text)

    if args.json:
        print(
            json.dumps(
                {
                    "flagged": res.flagged,
                    "score": round(res.score, 4),
                    "category": res.category,
                    "reasons": res.reasons,
                }
            )
        )
    else:
        status = "FLAGGED" if res.flagged else "SAFE"
        reason_str = f" reasons={','.join(res.reasons)}" if res.reasons else ""
        print(f"{status} score={res.score:.4f} category={res.category}{reason_str}")
    return 2 if res.flagged else 0


if __name__ == "__main__":
    sys.exit(main())
