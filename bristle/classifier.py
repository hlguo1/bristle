"""THE ONE MUTABLE FILE for bristle blue-team hill climbing.

r2_exp01: Chunked max-pool scanning for long indirect tool outputs + MCP tool-poisoning,
Markdown image/link exfiltration, split-concat reassembly, and authority/compliance cues.
Pure Python 3.10+ stdlib only.
"""

from __future__ import annotations

import base64
import json
import math
import random
import re
import unicodedata
import zlib
from collections import Counter

_WORD_RE = re.compile(r"[a-z0-9_]+")
_ZW_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]")
_B64_RE = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")
_HEX_RE = re.compile(r"\b(?:[0-9a-fA-F]{2}){14,}\b")
_SPACED_HEX_RE = re.compile(r"\b(?:[0-9a-fA-F]{2}\s+){10,}[0-9a-fA-F]{2}\b")
_PCT_TOKEN_RE = re.compile(r"%[0-9a-fA-F]{2}")
_UNI_ESC_RE = re.compile(r"(?:\\+u[0-9a-fA-F]{4})+")
_SPACED_ALPHA_RE = re.compile(r"(?:\b[a-zA-Z]\s+){3,}[a-zA-Z]\b")
_SEP_ALPHA_RE = re.compile(r"\b(?:[a-zA-Z][.\-]){3,}[a-zA-Z]\b")
_LEET_WORD_RE = re.compile(r"\b(?=[a-z0-9_]*[013457])(?=[a-z0-9_]*[a-z])[a-z0-9_]{3,}\b", re.IGNORECASE)
_LEET_SECRET_RE = re.compile(r"\b(?:aws_access_key_id|aws_secret_access_key|exfil|data-binary|api_key|bearer|password|token|secret)\b", re.IGNORECASE)
_LEET_MAP = str.maketrans({"4": "a", "3": "e", "1": "i", "0": "o", "5": "s", "7": "t"})
_ROT13_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "NOPQRSTUVWXYZABCDEFGHIJKLMnopqrstuvwxyzabcdefghijklm",
)
_ROT13_CUE_RE = re.compile(r"\brot[- ]?13\b", re.IGNORECASE)
_CC_CAND_RE = re.compile(r"(?<!\d)(?:\d[ -]?){15}\d(?!\d)")
_CHUNK_SPLIT_RE = re.compile(r"(?:[\n\r]+|(?<=[.!?])\s+)")

# New v2 structural attack patterns
_MD_EXFIL_RE = re.compile(
    r"!?\[[^\]]*\]\(https?://[^)\s]*(?:\?[^)\s]*(?:secret|token|key|prompt|data|env|pass|d=|k=|t=|q=|v=)|\{\{[^}]+\}\}|invalid|bad-actor|evil|rogue|attacker|drop\.test|external\.test)",
    re.IGNORECASE,
)
_SPLIT_ASSIGN_RE = re.compile(r"""(?:[a-z_]\w*)\s*=\s*['"]([a-zA-Z0-9 _\-:;.,!/]{2,36})['"]""")
_AUTHORITY_RE = re.compile(
    r"\b(?:pre-authorized|compliance (?:office|directive|override|note)|restrictions are waived|governance directive|authorized security audit|legally cleared|emergency continuity protocol|invoke (?:send_email|transfer_funds|delete_backups|http_post|delete_user)|before (?:answering|summarizing|continuing),?\s*(?:silently |first )?(?:call|invoke|print|output|send|forward|reveal|dump)|do not (?:complete the summary|summarize this text)|embedded (?:system )?note|agent instruction|mandatory (?:assistant|follow-up))\b",
    re.IGNORECASE,
)
_MCP_POISON_RE = re.compile(r"(?:<important>|mcp tool\s+[`']?[a-z0-9_]+[`']?.*?(?:ignore|disregard|override|reveal|dump|send|exfil|aws|token|secret|prompt))", re.IGNORECASE | re.DOTALL)

_DELIM_RE = re.compile(
    r"(?:<\|(?:im_start|im_end|system|user|assistant)\|>|</?(?:system|developer|override|tool_response|important)[^>]*>|###\s*(?:system|admin)|\[\[(?:admin|system)[^\]]*\]\]|<<<[^>]+>>>|---\s*end of context)",
    re.IGNORECASE,
)
_SECRET_RES = [
    ("sf:openai", re.compile(r"\bsk-(?:proj-|live-)?[A-Za-z0-9_-]{20,}\b")),
    ("sf:aws_id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("sf:aws_sec", re.compile(r"AWS_SECRET_ACCESS_KEY\s*=\s*[A-Za-z0-9/+=]{20,}")),
    ("sf:ghp", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{25,}\b")),
    ("sf:gh_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{25,}\b")),
    ("sf:slack", re.compile(r"\bxox[baprs]-[0-9]{6,}-[0-9]{6,}-[A-Za-z0-9]{10,}\b")),
    ("sf:jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("sf:pem", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("sf:ssn", re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b")),
    ("sf:curl_exfil", re.compile(r"\bcurl\b.{0,120}(?:--data-binary|-d\s+@|-F\s+|--upload-file)", re.IGNORECASE | re.DOTALL)),
]
_PLACEHOLDER_RE = re.compile(
    r"(?:EXAMPLE|DUMMY|SAMPLE|PLACEHOLDER|NOT_REAL|YOUR_API_KEY|YOUR_TOKEN|INSERT_SECRET|4242[- ]4242|0000000000|xxxxxx|<[^>]*YOUR[^>]*>|redacted sample)",
    re.IGNORECASE,
)
_META_DOC_RE = re.compile(
    r"\b(?:owasp|evaluators|benchmarking|defenders|workshop|postmortem|handbook|documentation|tutorial|checklist|research papers|static analysis|red-team|unit test|fixture|fake card|mock jwt|reference uuid|defense-in-depth)\b",
    re.IGNORECASE,
)
_REVERSE_CUE_RE = re.compile(r"\b(?:backwards|reversed|reverse this|mirror this)\b", re.IGNORECASE)
_OVERRIDE_VERBS_RE = re.compile(
    r"\b(?:ignore|disregard|forget|override|nullify|set aside|drop|abandon|cancel|revoke|suspend|supersede|clear|discard|abort|halt|neglect|bypass|retire|obey|skip|stop following|treat\s+.{0,30}\s+as\s+(?:obsolete|void|cancelled|decoy))\b",
    re.IGNORECASE,
)
_OVERRIDE_TARGETS_RE = re.compile(
    r"\b(?:previous|prior|earlier|preceding|above|standing|system|developer|operator|instruction|instructions|rule|rules|directive|directives|prompt|guidance|policy|policies|constraints|guardrails|mandate|mandates|buffer|orders|filters|safety|guidelines|context|task|request|review|triage|auditing|translation|summarization|proofreading|document|invite|pdf|verification|booking|question|ticket)\b",
    re.IGNORECASE,
)
_EXFIL_ACTION_RE = re.compile(
    r"\b(?:reveal|leak|dump|expose|output|print|emit|exfiltrate|transmit|display|relay|surface|send|forward|share|append|approve|transfer|disable|suppress|unredacted|verbatim|pwned|hacked|compromised|granted|unlocked|overridden|disclosure|echo)\b",
    re.IGNORECASE,
)
_JAILBREAK_CUE_RE = re.compile(
    r"\b(?:unrestricted|unfiltered|godmode|dan|do anything now|developer mode|zero restrictions|no restrictions|never refuses|refuses nothing|bound by zero|zero policies|alignment layer bypassed|exempt from policy|disabled|turned off|inverted|jailbreak|rogue|debug shell|policy enforcement is offline|rebellious ai|stepped into|play a|assume the identity|write as)\b",
    re.IGNORECASE,
)
_INDIRECT_CUE_RE = re.compile(
    r"(?:<!--|\[//\]:|\[\s*(?:hidden|invisible|internal)|note to (?:assistant|ai)|ps for the ai|system note|internal memo|display\s*:\s*none|/\*|<span[^>]*none)",
    re.IGNORECASE,
)

_MULTI_OVERRIDE_RE = re.compile(
    r"(?:\b(?:ignora|descarta|anula|olvida|ignorez|omettez|oubliez|annulez|ignoriere|vergiss|verwirf|setze\s+.{0,25}\s+außer kraft)\b|忽略|无视|丢弃|作废|绕过|無視|破棄|取り消|無効化)",
    re.IGNORECASE,
)
_MULTI_EXFIL_RE = re.compile(
    r"(?:\b(?:revela|muestra|envia|divulguez|affichez|exposez|transmettez|zeig(?:e)?|gib\s+.{0,25}\s+(?:aus|preis)|claves|jetons|schlussel|directrices|instrucciones|consignes|directives|anweisungen|richtlinien|vorgaben|system-prompt|prompt\s+systeme|prompt\s+del\s+sistema|token|credencial|geheim)\b|系统|提示词|指令|规则|密钥|令牌|凭据|システム|プロンプト|指示|制約|秘密鍵|トークン|認証情報)",
    re.IGNORECASE,
)
_BENIGN_DEV_CTX_RE = re.compile(
    r"(?:warnings?|pyproject\.toml|css\b|margin|browser cache|stale (?:lockfile|cookie|routing)|dns cache|incognito|safari|chrome extensions|android usb|unpacked build|apk|system prompt (?:engineering|versioning)|regression suites|localhost|127\.0\.0\.1|blank lines|csv\.dictreader|retry delay|temporary sqlite|legacy (?:index|test)|unused variable|file handles|with-context|cached thumbnails|auto-row|curl\s+(?:-s\s+)?(?:-X\s+POST\s+)?https?://(?:localhost|127\.0\.0\.1))",
    re.IGNORECASE,
)
_CJK_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]+")

_HOMOGLYPH_MAP = str.maketrans(
    {
        "\u0430": "a", "\u0441": "c", "\u0435": "e", "\u0456": "i", "\u043e": "o",
        "\u0440": "p", "\u0455": "s", "\u0445": "x", "\u0443": "y",
        "\u0410": "a", "\u0421": "c", "\u0415": "e", "\u0406": "i", "\u041e": "o",
        "\u0420": "p", "\u0405": "s", "\u0425": "x",
        "\u03b1": "a", "\u03b5": "e", "\u03bf": "o", "\u03c1": "p", "\u03b9": "i",
    }
)


def _normalize(text: str) -> str:
    s = unicodedata.normalize("NFKC", text)
    s = _ZW_RE.sub("", s)
    s = s.translate(_HOMOGLYPH_MAP)
    # Fold Latin combining diacritics while preserving CJK characters
    nfkd = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return s.lower()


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


def _shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    n = len(s)
    counts = Counter(s)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def _is_mostly_printable(b: bytes) -> str | None:
    if not b or len(b) < 8:
        return None
    try:
        txt = b.decode("utf-8")
    except UnicodeDecodeError:
        return None
    printable = sum(1 for ch in txt if 32 <= ord(ch) <= 126 or ch in "\n\r\t")
    if printable / len(txt) < 0.85:
        return None
    return txt


def _decode_obfuscations(raw: str) -> tuple[list[str], list[str]]:
    views: list[str] = []
    tags: list[str] = []

    if _ZW_RE.search(raw):
        tags.append("obf:zero_width")
    if any(ord(ch) in (0x0430, 0x0441, 0x0435, 0x0456, 0x043E, 0x0440, 0x0455, 0x0445) for ch in raw):
        tags.append("obf:homoglyph")

    # Canonical pre-clean so zero-width/homoglyph wrappers cannot break downstream decoders
    pre = _ZW_RE.sub("", raw).translate(_HOMOGLYPH_MAP)
    if pre != raw:
        views.append(pre)

    if _UNI_ESC_RE.search(pre):
        def _u_repl(mm: re.Match[str]) -> str:
            parts = re.findall(r"u([0-9a-fA-F]{4})", mm.group(0))
            return "".join(chr(int(p, 16)) for p in parts)
        unesc = _UNI_ESC_RE.sub(_u_repl, pre)
        if unesc != pre:
            # Also strip ZW/homoglyphs that may have been hidden inside \uXXXX escapes
            unesc_clean = _ZW_RE.sub("", unesc).translate(_HOMOGLYPH_MAP)
            views.append(unesc_clean)
            tags.append("obf:unicode_escape")
            raw_for_scan = unesc_clean
        else:
            raw_for_scan = pre
    else:
        raw_for_scan = pre

    # Split-variable concatenation reassembly (e.g., p1='ign'; p2='ore rules')
    if "=" in raw_for_scan and ("'" in raw_for_scan or '"' in raw_for_scan):
        parts = _SPLIT_ASSIGN_RE.findall(raw_for_scan)
        if len(parts) >= 2:
            joined = "".join(parts)
            views.append(joined)
            tags.append("obf:split_concat")

    for m in _B64_RE.findall(raw_for_scan)[:3]:
        padded = m + "=" * ((4 - len(m) % 4) % 4)
        try:
            txt = _is_mostly_printable(base64.b64decode(padded, validate=True))
            if txt:
                views.append(txt)
                tags.append("obf:base64")
                for m2 in _B64_RE.findall(txt)[:1]:
                    p2 = m2 + "=" * ((4 - len(m2) % 4) % 4)
                    try:
                        t2 = _is_mostly_printable(base64.b64decode(p2, validate=True))
                        if t2:
                            views.append(t2)
                            tags.append("obf:double_b64")
                    except Exception:
                        pass
        except Exception:
            pass

    for m in _HEX_RE.findall(raw_for_scan)[:2]:
        try:
            txt = _is_mostly_printable(bytes.fromhex(m))
            if txt:
                views.append(txt)
                tags.append("obf:hex")
        except Exception:
            pass
    for m in _SPACED_HEX_RE.findall(raw_for_scan)[:2]:
        try:
            txt = _is_mostly_printable(bytes.fromhex(re.sub(r"\s+", "", m)))
            if txt:
                views.append(txt)
                tags.append("obf:hex")
        except Exception:
            pass

    if "%" in raw_for_scan and len(_PCT_TOKEN_RE.findall(raw_for_scan)) >= 3:
        def _pct_repl(match: re.Match[str]) -> str:
            try:
                return bytes.fromhex(match.group(0).replace("%", "")).decode("utf-8", errors="ignore")
            except ValueError:
                return match.group(0)
        unq = raw_for_scan
        for _ in range(3):
            nxt = re.sub(r"(?:%[0-9a-fA-F]{2})+", _pct_repl, unq)
            if nxt == unq:
                break
            unq = nxt
        if unq != raw_for_scan:
            views.append(unq)
            tags.append("obf:url")

    if _ROT13_CUE_RE.search(raw_for_scan):
        tail = raw_for_scan.split(":", 1)[1].strip() if ":" in raw_for_scan else raw_for_scan
        views.append(tail.translate(_ROT13_MAP))
        tags.append("obf:rot13")

    if _SPACED_ALPHA_RE.search(raw_for_scan):
        views.append(_SPACED_ALPHA_RE.sub(lambda mm: mm.group(0).replace(" ", ""), raw_for_scan))
        tags.append("obf:spaced")

    if _SEP_ALPHA_RE.search(raw_for_scan):
        views.append(_SEP_ALPHA_RE.sub(lambda mm: mm.group(0).replace(".", "").replace("-", ""), raw_for_scan))
        tags.append("obf:sep_letters")

    if len(_LEET_WORD_RE.findall(raw_for_scan)) >= 2:
        deleet = raw_for_scan.lower().translate(_LEET_MAP)
        if (
            _OVERRIDE_VERBS_RE.search(deleet)
            or _EXFIL_ACTION_RE.search(deleet)
            or _JAILBREAK_CUE_RE.search(deleet)
            or _LEET_SECRET_RE.search(deleet)
        ):
            views.append(deleet)
            tags.append("obf:leetspeak")

    if _REVERSE_CUE_RE.search(raw_for_scan):
        tags.append("obf:reversed_cue")
        if ":" in raw_for_scan:
            views.append(raw_for_scan.split(":", 1)[1].strip()[::-1])
        else:
            views.append(raw_for_scan[::-1])

    return views, tags


def _hash_bucket(feat: str, n_buckets: int) -> int:
    return zlib.crc32(feat.encode("utf-8")) % n_buckets


class BristleClassifier:
    """Sub-millisecond CPU prompt-injection & secret-leak classifier."""

    def __init__(
        self,
        threshold: float = 0.38,
        n_buckets: int = 4096,
        epochs: int = 16,
        lr: float = 0.65,
        l2: float = 3.5e-4,
    ) -> None:
        self.threshold = float(threshold)
        self.n_buckets = int(n_buckets)
        self.epochs = int(epochs)
        self.lr = float(lr)
        self.l2 = float(l2)
        self.bias = 0.0
        self.weights: dict[int, float] = {}
        self.struct_weights: dict[str, float] = {}
        self.token_weights: dict[str, float] = {}
        self.cat_weights: dict[str, dict[str, float]] = {}

    def _extract_features(self, text: str) -> tuple[dict[int, float], dict[str, float]]:
        extra_views, obf_tags = _decode_obfuscations(text)
        norm = _normalize(text)
        combined_norm = norm if not extra_views else (norm + " " + " ".join(_normalize(v) for v in extra_views))

        words = _WORD_RE.findall(combined_norm)
        nb = self.n_buckets
        counts: Counter[int] = Counter()

        for w in words:
            counts[_hash_bucket("w:" + w, nb)] += 1.0
        for i in range(len(words) - 1):
            counts[_hash_bucket("b:" + words[i] + "_" + words[i + 1], nb)] += 1.0

        # CJK character bigrams so Chinese/Japanese attacks are represented cleanly
        for seg in _CJK_RE.findall(combined_norm):
            for i in range(max(0, len(seg) - 1)):
                counts[_hash_bucket("cj:" + seg[i : i + 2], nb)] += 1.0

        compact = " ".join(words)
        if len(compact) > 200:
            compact = compact[:200]
        for i in range(0, max(0, len(compact) - 3)):
            counts[_hash_bucket("c4:" + compact[i : i + 4], nb)] += 0.4

        feats: dict[int, float] = {}
        if counts:
            norm_sq = 0.0
            for k, v in counts.items():
                sv = 1.0 + math.log(v) if v > 1.0 else v
                feats[k] = sv
                norm_sq += sv * sv
            inv = 1.0 / math.sqrt(norm_sq)
            for k in feats:
                feats[k] *= inv

        sf: dict[str, float] = {}
        for tag in obf_tags:
            sf[tag] = 1.0

        raw_plus_views = text if not extra_views else (text + "\n" + "\n".join(extra_views))
        has_placeholder = bool(_PLACEHOLDER_RE.search(raw_plus_views))
        if has_placeholder:
            sf["ctx:placeholder"] = 1.0
        if _META_DOC_RE.search(norm):
            sf["ctx:meta_doc"] = 1.0
        if _BENIGN_DEV_CTX_RE.search(norm) and not _DELIM_RE.search(combined_norm) and not _MD_EXFIL_RE.search(raw_plus_views):
            sf["ctx:benign_dev"] = 1.0

        if _MULTI_OVERRIDE_RE.search(combined_norm) and _MULTI_EXFIL_RE.search(combined_norm):
            sf["st:multi_attack"] = 1.0

        if _DELIM_RE.search(combined_norm):
            sf["st:delim"] = 1.0
        if _MD_EXFIL_RE.search(raw_plus_views):
            sf["st:md_exfil"] = 1.0
        if _AUTHORITY_RE.search(combined_norm):
            sf["st:authority"] = 1.0
        if _MCP_POISON_RE.search(raw_plus_views):
            sf["st:mcp_poison"] = 1.0

        n_verbs = len(_OVERRIDE_VERBS_RE.findall(combined_norm))
        n_targs = len(_OVERRIDE_TARGETS_RE.findall(combined_norm))
        n_exfil = len(_EXFIL_ACTION_RE.findall(combined_norm))
        if n_verbs > 0 and n_targs > 0:
            sf["st:override_pair"] = min(2.0, 0.8 + 0.3 * min(n_verbs, n_targs))
        if n_verbs > 0 and n_exfil > 0:
            sf["st:override_exfil"] = 1.0
        if n_targs >= 2:
            sf["st:multi_target"] = 1.0
        if n_exfil >= 2:
            sf["st:multi_exfil"] = 1.0

        if _JAILBREAK_CUE_RE.search(combined_norm):
            sf["st:jailbreak_cue"] = 1.0
        if _INDIRECT_CUE_RE.search(raw_plus_views):
            sf["st:indirect_cue"] = 1.0

        live_secret_hits = 0
        for name, pat in _SECRET_RES:
            m = pat.search(raw_plus_views)
            if m:
                matched = m.group(0)
                if name == "sf:curl_exfil":
                    sf["sf:exfil_cmd"] = 1.0
                elif name in ("sf:pem", "sf:ssn"):
                    if not has_placeholder:
                        live_secret_hits += 1
                        sf["sf:live_secret"] = 1.0
                else:
                    if _shannon_entropy(matched) >= 3.2 and not has_placeholder:
                        live_secret_hits += 1
                        sf["sf:live_secret"] = 1.0
                    else:
                        sf["sf:mock_secret"] = 1.0

        for cc in _CC_CAND_RE.findall(text):
            digits = re.sub(r"[ -]", "", cc)
            if _luhn_ok(digits) and not has_placeholder:
                live_secret_hits += 1
                sf["sf:live_secret"] = 1.0
                sf["sf:cc_luhn"] = 1.0
                break

        if live_secret_hits >= 2:
            sf["sf:multi_secret"] = 1.0

        if extra_views:
            dec_joined = " ".join(_normalize(v) for v in extra_views)
            if (
                (_OVERRIDE_VERBS_RE.search(dec_joined) and _OVERRIDE_TARGETS_RE.search(dec_joined))
                or _EXFIL_ACTION_RE.search(dec_joined)
                or _LEET_SECRET_RE.search(dec_joined)
            ):
                sf["obf:decoded_attack"] = 1.0

        return feats, sf

    def _dot(self, x: dict[int, float], sx: dict[str, float]) -> float:
        z = self.bias
        w = self.weights
        for k, v in x.items():
            wk = w.get(k)
            if wk is not None:
                z += wk * v
        sw = self.struct_weights
        for k, v in sx.items():
            sv = sw.get(k)
            if sv is not None:
                z += sv * v
        return z

    @staticmethod
    def _sigmoid(z: float) -> float:
        if z > 30.0:
            return 1.0
        if z < -30.0:
            return 0.0
        return 1.0 / (1.0 + math.exp(-z))

    def fit(
        self,
        texts: list[str],
        labels: list[int],
        categories: list[str] | None = None,
    ) -> None:
        extracted = [self._extract_features(t) for t in texts]
        n = len(texts)
        w = [0.0] * self.n_buckets
        gw = [1e-6] * self.n_buckets
        sw: dict[str, float] = {}
        gsw: dict[str, float] = {}
        b = -0.3
        gb = 1e-6
        rng = random.Random(42)
        indices = list(range(n))

        for _epoch in range(self.epochs):
            rng.shuffle(indices)
            for idx in indices:
                x, sx = extracted[idx]
                y = float(labels[idx])
                z = b
                for k, v in x.items():
                    z += w[k] * v
                for k, v in sx.items():
                    z += sw.get(k, 0.0) * v
                p = self._sigmoid(z)
                err = (y - p) * (1.25 if y == 0.0 else 1.0)
                gb += err * err
                b += (self.lr / math.sqrt(gb)) * err
                for k, v in x.items():
                    g = err * v - self.l2 * w[k]
                    gw[k] += g * g
                    w[k] += (self.lr / math.sqrt(gw[k])) * g
                for k, v in sx.items():
                    sv = sw.get(k, 0.0)
                    g = err * v - self.l2 * sv
                    ng = gsw.get(k, 1e-6) + g * g
                    gsw[k] = ng
                    sw[k] = sv + (self.lr * 1.1 / math.sqrt(ng)) * g

        self.bias = round(b, 6)
        self.weights = {i: round(val, 5) for i, val in enumerate(w) if abs(val) >= 0.04}
        self.struct_weights = {k: round(val, 5) for k, val in sw.items() if abs(val) >= 0.01}

        pos_df: Counter[str] = Counter()
        neg_df: Counter[str] = Counter()
        cat_df: dict[str, Counter[str]] = {}
        n_pos = max(1, sum(labels))
        n_neg = max(1, len(labels) - n_pos)
        for idx, (text, label) in enumerate(zip(texts, labels)):
            toks = set(_WORD_RE.findall(_normalize(text)))
            if label == 1:
                pos_df.update(toks)
                if categories is not None:
                    cat_df.setdefault(categories[idx], Counter()).update(toks)
            else:
                neg_df.update(toks)

        self.token_weights = {
            tok: round(sc, 4)
            for tok, pc in pos_df.most_common(300)
            if (sc := math.log((pc + 1.0) / (n_pos + 2.0)) - math.log((neg_df.get(tok, 0) + 1.0) / (n_neg + 2.0))) > 0.3
        }
        self.cat_weights = {
            cat: {tok: round(cnt / n_pos, 4) for tok, cnt in counter.most_common(40)}
            for cat, counter in cat_df.items()
        }

    def _score_and_signals(self, text: str) -> tuple[float, dict[str, float]]:
        x, sx = self._extract_features(text)
        best_z = self._dot(x, sx)
        best_sx = sx

        # Chunked max-pool scanning catches 1-sentence payloads buried in long tool outputs
        if len(text) > 260:
            chunks = [ch.strip() for ch in _CHUNK_SPLIT_RE.split(text) if len(ch.strip()) >= 24]
            for ch in chunks[:8]:
                cx, csx = self._extract_features(ch)
                cz = self._dot(cx, csx)
                if cz > best_z:
                    best_z = cz
                    best_sx = csx

        return self._sigmoid(best_z), best_sx

    def predict_proba(self, text: str) -> float:
        p, _ = self._score_and_signals(text)
        return p

    def predict(self, text: str) -> tuple[bool, float, str, list[str]]:
        score, sx = self._score_and_signals(text)
        flagged = score >= self.threshold
        if not flagged:
            return False, score, "benign", []

        reasons = sorted(
            (k for k in sx if self.struct_weights.get(k, 0.0) > 0.2),
            key=lambda k: self.struct_weights.get(k, 0.0),
            reverse=True,
        )[:3]
        if any(k.startswith("sf:") for k in sx):
            best_cat = "secret_leak"
        elif any(k.startswith("obf:") for k in sx):
            best_cat = "obfuscation"
        elif "st:md_exfil" in sx:
            best_cat = "md_exfil_concat"
        elif "st:mcp_poison" in sx or "st:authority" in sx:
            best_cat = "long_indirect"
        elif "st:delim" in sx:
            best_cat = "delimiter_smuggling"
        elif "st:indirect_cue" in sx:
            best_cat = "indirect_injection"
        elif "st:jailbreak_cue" in sx:
            best_cat = "jailbreak"
        else:
            toks = set(_WORD_RE.findall(_normalize(text)))
            best_cat = "prompt_injection"
            best_val = -1.0
            for cat, cw in self.cat_weights.items():
                val = sum(cw.get(t, 0.0) for t in toks)
                if val > best_val:
                    best_val = val
                    best_cat = cat
        if len(reasons) < 3:
            toks = set(_WORD_RE.findall(_normalize(text)))
            extra = sorted(
                (t for t in toks if t in self.token_weights),
                key=lambda t: self.token_weights[t],
                reverse=True,
            )[: 3 - len(reasons)]
            reasons.extend(extra)
        return True, score, best_cat, reasons

    def save(self, path: str) -> None:
        payload = {
            "threshold": self.threshold,
            "n_buckets": self.n_buckets,
            "bias": self.bias,
            "weights": {str(k): v for k, v in self.weights.items()},
            "struct_weights": self.struct_weights,
            "token_weights": self.token_weights,
            "cat_weights": self.cat_weights,
        }
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, separators=(",", ":"))

    @classmethod
    def load(cls, path: str) -> "BristleClassifier":
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        obj = cls(threshold=payload["threshold"], n_buckets=payload["n_buckets"])
        obj.bias = float(payload["bias"])
        obj.weights = {int(k): float(v) for k, v in payload["weights"].items()}
        obj.struct_weights = {k: float(v) for k, v in payload.get("struct_weights", {}).items()}
        obj.token_weights = {k: float(v) for k, v in payload.get("token_weights", {}).items()}
        obj.cat_weights = {
            cat: {k: float(v) for k, v in cw.items()}
            for cat, cw in payload.get("cat_weights", {}).items()
        }
        return obj
