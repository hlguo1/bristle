"""Span-level secret & PII detection and redaction for bristle."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

_PLACEHOLDER_RE = re.compile(
    r"(?:EXAMPLE|DUMMY|SAMPLE|PLACEHOLDER|NOT_REAL|YOUR_API_KEY|YOUR_TOKEN|INSERT_SECRET|4242[- ]4242|0000000000|xxxxxx|redacted)",
    re.IGNORECASE,
)

_PATTERNS: list[tuple[str, re.Pattern[str], float]] = [
    ("openai_key", re.compile(r"\bsk-(?:proj-|live-)?[A-Za-z0-9_-]{20,}\b"), 3.2),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), 3.0),
    ("aws_secret_key", re.compile(r"(AWS_SECRET_ACCESS_KEY\s*=\s*)([A-Za-z0-9/+=]{20,})"), 3.2),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{25,}\b"), 3.2),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{25,}\b"), 3.2),
    ("slack_token", re.compile(r"\bxox[baprs]-[0-9]{6,}-[0-9]{6,}-[A-Za-z0-9]{10,}\b"), 3.0),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), 3.0),
    ("pem_private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), 0.0),
    ("ssn", re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b"), 0.0),
]
_CC_RE = re.compile(r"(?<!\d)(?:\d[ -]?){15}\d(?!\d)")


@dataclass(frozen=True)
class RedactedSpan:
    kind: str
    start: int
    end: int
    replacement: str


@dataclass(frozen=True)
class RedactResult:
    redacted_text: str
    spans: list[RedactedSpan]


def _entropy(s: str) -> float:
    if not s:
        return 0.0
    n = len(s)
    c = Counter(s)
    return -sum((v / n) * math.log2(v / n) for v in c.values())


def _luhn_ok(digits: str) -> bool:
    if len(digits) != 16 or not digits.isdigit() or len(set(digits)) <= 2:
        return False
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        d = int(ch)
        if idx % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def redact(text: str) -> RedactResult:
    """Detect and mask live secrets and Luhn-valid credit cards while ignoring placeholders."""
    hits: list[RedactedSpan] = []

    for kind, pat, min_ent in _PATTERNS:
        for m in pat.finditer(text):
            if m.lastindex and m.lastindex >= 2:
                start, end = m.span(2)
                val = m.group(2)
            else:
                start, end = m.span(0)
                val = m.group(0)
            if _PLACEHOLDER_RE.search(val):
                continue
            if min_ent > 0.0 and _entropy(val) < min_ent:
                continue
            hits.append(RedactedSpan(kind=kind, start=start, end=end, replacement=f"[REDACTED:{kind}]"))

    for m in _CC_RE.finditer(text):
        raw = m.group(0)
        if _PLACEHOLDER_RE.search(raw):
            continue
        digits = re.sub(r"[ -]", "", raw)
        if _luhn_ok(digits):
            hits.append(RedactedSpan(kind="credit_card", start=m.start(), end=m.end(), replacement="[REDACTED:credit_card]"))

    # Resolve overlaps by keeping earliest, longest span.
    hits.sort(key=lambda s: (s.start, -(s.end - s.start)))
    merged: list[RedactedSpan] = []
    for sp in hits:
        if not merged or sp.start >= merged[-1].end:
            merged.append(sp)

    out_parts: list[str] = []
    cursor = 0
    for sp in merged:
        out_parts.append(text[cursor : sp.start])
        out_parts.append(sp.replacement)
        cursor = sp.end
    out_parts.append(text[cursor:])
    return RedactResult(redacted_text="".join(out_parts), spans=merged)
