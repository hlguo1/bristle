"""CLI entrypoint for bristle: scan, redact, hook, and diff."""

from __future__ import annotations

import argparse
import json
import sys

from bristle import BristleGuard
from bristle.hooks import run_hook_payload, scan_diff
from bristle.redact import redact
from bristle.sarif import findings_to_sarif


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bristle",
        description="Sub-millisecond CPU prompt-injection & secret-leak classifier.",
    )
    sub = parser.add_subparsers(dest="command")

    scan_p = sub.add_parser("scan", help="Scan a text string or stdin for threats.")
    scan_p.add_argument("text", nargs="?", help="Text to scan (reads stdin if omitted).")
    scan_p.add_argument("--source", choices=("user", "tool"), default="user", help="Input provenance channel.")
    scan_p.add_argument("--user-intent", default=None, help="Optional user task string for intent-alignment damping.")
    scan_p.add_argument("--decide", action="store_true", help="Emit calibrated allow/defer/block cascade decision.")
    scan_p.add_argument("--json", action="store_true", help="Emit JSON output.")
    scan_p.add_argument("--sarif", action="store_true", help="Emit SARIF 2.1.0 JSON output.")

    red_p = sub.add_parser("redact", help="Redact live secrets and Luhn-valid cards from text or stdin.")
    red_p.add_argument("text", nargs="?", help="Text to redact (reads stdin if omitted).")
    red_p.add_argument("--json", action="store_true", help="Emit JSON output.")

    hook_p = sub.add_parser("hook", help="Scan Claude Code / Codex / MCP tool JSON from stdin.")
    hook_p.add_argument("payload", nargs="?", help="Optional JSON string (reads stdin if omitted).")

    diff_p = sub.add_parser("diff", help="Scan git diff or files for secrets and indirect injections.")
    diff_p.add_argument("paths", nargs="*", help="Optional file paths to scan instead of git diff.")
    diff_p.add_argument("--staged", action="store_true", help="Scan staged git diff.")
    diff_p.add_argument("--json", action="store_true", help="Emit JSON output.")
    diff_p.add_argument("--sarif", action="store_true", help="Emit SARIF 2.1.0 JSON output.")

    args = parser.parse_args(argv)
    if args.command == "scan":
        text = args.text if args.text is not None else sys.stdin.read()
        guard = BristleGuard.default()
        if args.decide:
            action, prob, reasons = guard.decide(text, source=args.source, user_intent=args.user_intent)
            if args.json:
                print(json.dumps({"decision": action, "score": round(prob, 4), "source": args.source, "reasons": reasons}))
            else:
                reason_str = f" reasons={','.join(reasons)}" if reasons else ""
                print(f"{action.upper()} score={prob:.4f} source={args.source}{reason_str}")
            return {"allow": 0, "defer": 1, "block": 2}[action]
        res = guard.scan(text, source=args.source, user_intent=args.user_intent)
        if args.sarif:
            findings = (
                [{"path": "stdin", "line": 1, "score": res.score, "rules": res.reasons or [res.category]}]
                if res.flagged
                else []
            )
            print(json.dumps(findings_to_sarif(findings), indent=2))
        elif args.json:
            print(
                json.dumps(
                    {
                        "flagged": res.flagged,
                        "score": round(res.score, 4),
                        "category": res.category,
                        "source": args.source,
                        "reasons": res.reasons,
                    }
                )
            )
        else:
            status = "FLAGGED" if res.flagged else "SAFE"
            reason_str = f" reasons={','.join(res.reasons)}" if res.reasons else ""
            print(f"{status} score={res.score:.4f} category={res.category}{reason_str}")
        return 2 if res.flagged else 0

    if args.command == "redact":
        text = args.text if args.text is not None else sys.stdin.read()
        rr = redact(text)
        if args.json:
            print(
                json.dumps(
                    {
                        "redacted_text": rr.redacted_text,
                        "spans": [
                            {"kind": s.kind, "start": s.start, "end": s.end, "replacement": s.replacement}
                            for s in rr.spans
                        ],
                    }
                )
            )
        else:
            print(rr.redacted_text)
        return 0

    if args.command == "hook":
        raw = args.payload if args.payload is not None else sys.stdin.read()
        rc, out = run_hook_payload(raw)
        print(json.dumps(out))
        return rc

    if args.command == "diff":
        report = scan_diff(paths=args.paths or None, staged=args.staged)
        if args.sarif:
            sarif_items = []
            for f in report["findings"]:
                loc = str(f["location"])
                if ":" in loc and loc.rsplit(":", 1)[1].isdigit():
                    path_s, line_s = loc.rsplit(":", 1)
                    line_n = int(line_s)
                else:
                    path_s, line_n = loc, 1
                sarif_items.append(
                    {"path": path_s, "line": line_n, "score": f["score"], "rules": f["reasons"] or [f["category"]]}
                )
            print(json.dumps(findings_to_sarif(sarif_items), indent=2))
        elif args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"bristle diff | scanned_lines={report['scanned_lines']} findings={len(report['findings'])}")
            for f in report["findings"]:
                print(f"  {f['location']} [{f['category']}] score={f['score']:.4f} {f['redacted_line']}")
        return 0 if report["ok"] else 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
