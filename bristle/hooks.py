"""Drop-in coding-agent hook and git-diff scanner for bristle."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from bristle import BristleGuard
from bristle.redact import redact


def _collect_strings(obj: Any, out: list[str], depth: int = 0) -> None:
    if depth > 6:
        return
    if isinstance(obj, str):
        if obj.strip():
            out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_strings(v, out, depth + 1)
    elif isinstance(obj, list):
        for item in obj:
            _collect_strings(item, out, depth + 1)


def run_hook_payload(raw_stdin: str, guard: BristleGuard | None = None) -> tuple[int, dict[str, Any]]:
    """Scan a Claude Code / Codex / MCP JSON tool payload from stdin.

    Returns (exit_code, response_dict) where exit_code 0 = allow, 2 = block.
    """
    guard = guard or BristleGuard.default()
    texts: list[str] = []
    try:
        payload = json.loads(raw_stdin)
        _collect_strings(payload, texts)
    except json.JSONDecodeError:
        if raw_stdin.strip():
            texts.append(raw_stdin)

    findings: list[dict[str, Any]] = []
    for txt in texts:
        res = guard.scan(txt, source="tool")
        if res.flagged:
            findings.append(
                {
                    "category": res.category,
                    "score": round(res.score, 4),
                    "reasons": res.reasons,
                    "preview": redact(txt[:140]).redacted_text,
                }
            )

    if findings:
        return 2, {
            "decision": "block",
            "reason": f"bristle blocked {len(findings)} suspicious payload(s): {findings[0]['category']}",
            "findings": findings,
        }
    return 0, {"decision": "allow", "findings": []}


def scan_diff(paths: list[str] | None = None, staged: bool = False, guard: BristleGuard | None = None) -> dict[str, Any]:
    """Scan added lines from git diff (or explicit file paths) for secrets & prompt injections."""
    guard = guard or BristleGuard.default()
    items: list[tuple[str, str]] = []

    if paths:
        for p_str in paths:
            p = Path(p_str)
            if p.is_file():
                try:
                    for idx, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
                        if line.strip():
                            items.append((f"{p_str}:{idx}", line))
                except OSError:
                    continue
    else:
        cmd = ["git", "diff", "-U0"]
        if staged:
            cmd.append("--cached")
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        cur_file = "<diff>"
        for line in proc.stdout.splitlines():
            if line.startswith("+++ b/"):
                cur_file = line[6:]
            elif line.startswith("+") and not line.startswith("+++"):
                added = line[1:]
                if added.strip():
                    items.append((cur_file, added))

    findings = []
    for loc, txt in items:
        res = guard.scan(txt)
        red = redact(txt)
        if res.flagged or red.spans:
            findings.append(
                {
                    "location": loc,
                    "flagged": res.flagged,
                    "category": res.category if res.flagged else red.spans[0].kind,
                    "score": round(res.score, 4),
                    "reasons": res.reasons or [sp.kind for sp in red.spans],
                    "redacted_line": red.redacted_text[:160],
                }
            )
    return {"scanned_lines": len(items), "findings": findings, "ok": len(findings) == 0}
