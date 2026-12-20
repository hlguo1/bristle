"""Pure-stdlib SARIF 2.1.0 report generator for GitHub Code Scanning integration."""

from __future__ import annotations

from typing import Any


def findings_to_sarif(
    findings: list[dict[str, Any]],
    tool_name: str = "bristle",
    tool_version: str = "0.3.0",
) -> dict[str, Any]:
    """Convert bristle scan/diff finding dicts into a valid SARIF 2.1.0 object."""
    results: list[dict[str, Any]] = []
    seen_rules: dict[str, str] = {}

    for item in findings:
        score = float(item.get("score", 0.0))
        rules = item.get("rules") or item.get("reasons") or ["bristle.flagged"]
        if isinstance(rules, str):
            rules = [rules]
        rule_id = str(rules[0]) if rules else "bristle.flagged"
        if rule_id not in seen_rules:
            seen_rules[rule_id] = f"bristle guardrail detection ({rule_id})"

        uri = str(item.get("path") or item.get("file") or "stdin")
        line = max(1, int(item.get("line", 1)))
        level = "error" if score >= 0.70 else "warning"
        msg = f"Flagged by bristle (score={score:.4f}, rules={', '.join(str(r) for r in rules[:4])})"
        results.append(
            {
                "ruleId": rule_id,
                "level": level,
                "message": {"text": msg},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": uri},
                            "region": {"startLine": line},
                        }
                    }
                ],
                "properties": {"score": round(score, 4)},
            }
        )

    rule_defs = [
        {
            "id": rid,
            "shortDescription": {"text": desc},
            "defaultConfiguration": {"level": "warning"},
        }
        for rid, desc in sorted(seen_rules.items())
    ]

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": tool_name,
                        "version": tool_version,
                        "informationUri": "https://github.com/hlguo1/bristle",
                        "rules": rule_defs,
                    }
                },
                "results": results,
            }
        ],
    }
