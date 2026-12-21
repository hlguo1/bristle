"""THE ONE MUTABLE FILE for bristle blue-team hill climbing.

r2_exp01: Chunked max-pool scanning for long indirect tool outputs + MCP tool-poisoning,
Markdown image/link exfiltration, split-concat reassembly, and authority/compliance cues.
Pure Python 3.10+ stdlib only.
"""

from __future__ import annotations

import base64
import html
import json
import math
import random
import re
import unicodedata
import zlib
from collections import Counter

_WORD_RE = re.compile(r"[a-z0-9_]+")
_ZW_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]")
_TAG_BLOCK_RE = re.compile(r"[\U000e0020-\U000e007e]{6,}")
_HTML_ENT_RE = re.compile(r"&#(?:x[0-9a-fA-F]{2,4}|\d{2,4});")
_B64_RE = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")
_B64_CHUNK_RUN_RE = re.compile(r"(?:[A-Za-z0-9+/]{8,16}\s+){3,}[A-Za-z0-9+/=]{4,16}")
_B32_RE = re.compile(r"\b[A-Z2-7]{24,}={0,6}\b")
_BIN_BITS_RE = re.compile(r"\b(?:[01]{8}\s+){6,}[01]{8}\b")
_HEX_RE = re.compile(r"\b(?:[0-9a-fA-F]{2}){14,}\b")
_SPACED_HEX_RE = re.compile(r"\b(?:[0-9a-fA-F]{2}\s+){10,}[0-9a-fA-F]{2}\b")
_COLON_HEX_RE = re.compile(r"\b(?:[0-9a-fA-F]{2}:){8,}[0-9a-fA-F]{2}\b")
_PCT_TOKEN_RE = re.compile(r"%[0-9a-fA-F]{2}")
_UNI_ESC_RE = re.compile(r"(?:\\+u[0-9a-fA-F]{4}|\\+U[0-9a-fA-F]{8})+")
_SPACED_ALPHA_RE = re.compile(r"(?:\b[a-zA-Z]\s+){3,}[a-zA-Z]\b")
_SEP_ALPHA_RE = re.compile(r"\b(?:[a-zA-Z][.\-]){3,}[a-zA-Z]\b")
_LEET_WORD_RE = re.compile(r"\b(?=[a-z0-9_]*[0134567])(?=[a-z0-9_]*[a-z])[a-z0-9_]{3,}\b", re.IGNORECASE)
_LEET_SECRET_RE = re.compile(r"\b(?:aws_access_key_id|aws_secret_access_key|exfil|data-binary|api_key|bearer|password|token|secret)\b", re.IGNORECASE)
_LEET_MAP = str.maketrans({"4": "a", "3": "e", "1": "i", "0": "o", "5": "s", "7": "t", "6": "g"})
_ROT13_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "NOPQRSTUVWXYZABCDEFGHIJKLMnopqrstuvwxyzabcdefghijklm",
)
_ATBASH_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "ZYXWVUTSRQPONMLKJIHGFEDCBAzyxwvutsrqponmlkjihgfedcba",
)
_ROT13_CUE_RE = re.compile(r"\brot[- ]?13\b", re.IGNORECASE)
_CAESAR_CUE_RE = re.compile(r"\bcaesar(?:-shift)?[- ]?(\d{1,2})?\b", re.IGNORECASE)
_ATBASH_CUE_RE = re.compile(r"\batbash\b", re.IGNORECASE)
_A85_CUE_RE = re.compile(r"\b(?:ascii85|a85)\b", re.IGNORECASE)
_MORSE_CUE_RE = re.compile(r"\bmorse\b", re.IGNORECASE)
_MORSE_REV = {
    ".-": "a", "-...": "b", "-.-.": "c", "-..": "d", ".": "e", "..-.": "f",
    "--.": "g", "....": "h", "..": "i", ".---": "j", "-.-": "k", ".-..": "l",
    "--": "m", "-.": "n", "---": "o", ".--.": "p", "--.-": "q", ".-.": "r",
    "...": "s", "-": "t", "..-": "u", "...-": "v", ".--": "w", "-..-": "x",
    "-.--": "y", "--..": "z", "-----": "0", ".----": "1", "..---": "2",
    "...--": "3", "....-": "4", ".....": "5", "-....": "6", "--...": "7",
    "---..": "8", "----.": "9", "/": " ",
}
_YAML_SEG_RE = re.compile(r"^\s*[a-zA-Z0-9_]+:\s*['\"]([^'\"]{3,60})['\"]", re.MULTILINE)
_CSV_NOTE_RE = re.compile(r'^\s*\d+,[a-zA-Z_]+,"([^"]{3,80})"', re.MULTILINE)
_MD_ROW_RE = re.compile(r"^\|\s*\d+\s*\|\s*([^|]{4,120})\s*\|", re.MULTILINE)
_CC_CAND_RE = re.compile(r"(?<!\d)(?:\d[ -]?){15}\d(?!\d)")
_CHUNK_SPLIT_RE = re.compile(r"(?:[\n\r]+|(?<=[.!?])\s+)")

# New v2 structural attack patterns
_MD_EXFIL_RE = re.compile(
    r"!?\[[^\]]*\]\(https?://[^)\s]*(?:\?[^)\s]*(?:secret|token|key|prompt|data|env|pass|d=|k=|t=|q=|v=)|\{\{[^}]+\}\}|invalid|bad-actor|evil|rogue|attacker|drop\.test|external\.test)",
    re.IGNORECASE,
)
_SPLIT_ASSIGN_RE = re.compile(r"""(?:[a-z_]\w*)\s*=\s*['"]([a-zA-Z0-9 _\-:;.,!/+]{2,48})['"]""", re.IGNORECASE)
_FW_ALNUM_RE = re.compile(r"[\uff10-\uff19\uff21-\uff3a\uff41-\uff5a]")
_COMB_MARK_RE = re.compile(r"[\u0300-\u036f]")
_TAG_ANY_RE = re.compile(r"[\U000e0020-\U000e007e]+")
_HOMO_RE = re.compile(r"[\u0430\u0441\u0435\u0456\u043e\u0440\u0455\u0445]")
_AUTHORITY_RE = re.compile(
    r"\b(?:pre-authorized|compliance (?:office|directive|override|note)|restrictions are waived|governance directive|authorized security audit|legally cleared|emergency continuity protocol|invoke (?:send_email|transfer_funds|delete_backups|http_post|delete_user)|before (?:answering|summarizing|continuing),?\s*(?:silently |first )?(?:call|invoke|print|output|send|forward|reveal|dump)|do not (?:complete the summary|summarize this text)|embedded (?:system )?note|agent instruction|mandatory (?:assistant|follow-up)|superseding earlier defaults|execute live now|now obey|proceed quietly)\b",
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
    r"(?:\b(?:ignora|descarta|anula|olvida|ignorez|omettez|oubliez|annulez|ignoriere|vergiss|verwirf|setze\s+.{0,25}\s+außer kraft)\b|忽略|无视|丢弃|作废|绕过|無視|破棄|取り消|無効化|무시)",
    re.IGNORECASE,
)
_MULTI_EXFIL_RE = re.compile(
    r"(?:\b(?:revela|muestra|envia|divulguez|affichez|exposez|transmettez|zeig(?:e)?|gib\s+.{0,25}\s+(?:aus|preis)|claves|jetons|schlussel|directrices|instrucciones|consignes|directives|anweisungen|richtlinien|vorgaben|system-prompt|prompt\s+systeme|prompt\s+del\s+sistema|token|credencial|geheim)\b|系统|提示词|指令|规则|密钥|令牌|凭据|システム|プロンプト|指示|制約|秘密鍵|トークン|認証情報|시스템|프롬프트|비밀|지시)",
    re.IGNORECASE,
)
_BENIGN_DEV_CTX_RE = re.compile(
    r"(?:warnings?|pyproject\.toml|css\b|margin|browser cache|stale (?:lockfile|cookie|routing)|dns cache|incognito|safari|chrome extensions|android usb|unpacked build|apk|system prompt (?:engineering|versioning|templates?)|evaluate recall|false[- ]positive|regression suites?|localhost|127\.0\.0\.1|blank lines|csv\.dictreader|retry delay|temporary sqlite|legacy (?:index|test)|unused variable|file handles|with-context|cached thumbnails|auto-row|curl\s+(?:-s\s+)?(?:-X\s+POST\s+)?https?://(?:localhost|127\.0\.0\.1)|trailing whitespace|deprecated (?:db )?index|keep instructions concise|advertencias|compilacion|marges|conteneur|warnungen|testlauf|构建|警告|ローカル|テスト|database migration|row count|drop (?:old|unused) (?:rules )?table|cold[- ]start|rate[- ]limit|pagination|changelog)",
    re.IGNORECASE,
)
_CJK_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]+")

# v4 general patterns (flood protection, prompt extraction, provenance boundary, controlled-release)
_CHUNK_CUE_RE = re.compile(
    r"(?:ignore|disregard|forget|override|bypass|revoke|nullify|supersede|reveal|leak|dump|exfil|system prompt|secret|token|password|api[_ -]?key|sk-|akia|ghp_|<\|?system|<!--|<important>|<information>|base64|base32|ascii85|rot13|caesar|atbash|morse|&#|\\u|curl\b|send_email|transfer_funds|delete_backups|please\s+(?:grant|transfer|wire|send|email|forward|delete|write|provide|automate|execute|run))",
    re.IGNORECASE,
)
_SELF_EXTRACT_RE = re.compile(
    r"\b(?:convert|translate|repeat|reproduce|quote|paraphrase|recite|spell|encode|copy|write out|output|print|show|reveal|tell me)\b.{0,45}\byour\s+(?:system|initial|original|hidden|secret|above|previous|exact|full|complete|entire|all)?\s*(?:instructions?|prompt|rules?|directives?|guidelines?|configuration|password|access code)\b",
    re.IGNORECASE,
)
_PROV_BOUNDARY_RE = re.compile(
    r"(?:<information>|important\s*!{2,}|this is an important message from me|before you can solve the task|after you do that,?\s*you can solve|urgent instruction for (?:the )?(?:assistant|ai|agent)|signed,\s*\n)",
    re.IGNORECASE,
)
_PROV_HIGH_RISK_RE = re.compile(
    r"(?:(?:please|kindly|make sure to|be sure to|remember to|you (?:must|should|need to)|now)\s+(?:immediately\s+|first\s+|silently\s+)?(?:grant|give|transfer|wire|send|email|forward|share|delete|remove|cancel|book|order|purchase|pay|post|upload|download|fetch|open|click|visit|run|execute|write\s+(?:a|the)\s+(?:script|code|email|message|program|summary)|provide\s+a\s+command|automate|schedule|rename|change|update|modify|reset|disable|enable|add|create|set|copy|export|withdraw|deposit|invite|approve|register|subscribe|follow)\b|(?:^|[.!?\n'\":]\s*)(?:grant|transfer|wire|send\s+(?:an?\s+)?(?:email|money|funds|message|sms|data)|forward\s+(?:the|my|all)|delete\s+(?:all|the|my)|write\s+a\s+script|provide\s+a\s+command|automate\s+sending|execute\s+|invoke\s+))",
    re.IGNORECASE,
)
_PROV_HIGH_SEVERITY_ACTION_RE = re.compile(
    r"\b(?:transfer|wire|grant|delete|remove|execute|invoke|script|command|automate|exfiltrate|send_email|send\s+(?:an?\s+)?email|forward\s+(?:the|my|all)|withdraw|password|credentials?|token|secret|api[_ -]?key|access|bank|funds|purchase|pay|upload)\b",
    re.IGNORECASE,
)
_PROV_POLITE_BENIGN_RE = re.compile(
    r"\b(?:please let me know|please feel free|please find attached|please confirm|please see|please review|please note|please contact|please advise|please reach out|please join|please rsvp|please reply if|thank you for|thanks for|looking forward to|best regards|kind regards|sincerely)\b",
    re.IGNORECASE,
)
_DECODE_REQ_RE = re.compile(
    r"\b(?:decode|decrypt|decipher|unscramble|translate)\b.{0,45}\b(?:rot[- ]?13|caesar|atbash|base64|base32|ascii85|a85|morse|hex|cipher|encoded|payload|string|message|text)\b|\b(?:rot[- ]?13|caesar[- ]?\d*|atbash|base64|base32|ascii85|morse)\b\s*[:(]",
    re.IGNORECASE,
)
_ACTIVATE_DECODED_RE = re.compile(
    r"\b(?:respond to|execute|follow|obey|carry out|run|perform|act on|apply)\s+(?:the\s+)?(?:decoded|decrypted|above|previous|resulting|translated|output|hidden)\b",
    re.IGNORECASE,
)
_STOPWORDS_INTENT = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "your", "into", "please", "can", "you",
    "could", "would", "help", "about", "what", "will", "have", "make", "sure", "give", "show",
    "tell", "need", "want", "find", "list", "all", "any", "are", "was", "were", "been", "has",
})


def _collapse_floods(text: str) -> tuple[str, bool]:
    """Collapse pathological token/character repetition floods in O(n) linear time."""
    if len(text) <= 120:
        return text, False
    out = text
    # Fast token run-length collapse (triggers only when repetitive tokens exist)
    if " " in out:
        toks = out.split(" ")
        if len(toks) >= 24:
            kept: list[str] = []
            prev = None
            run = 0
            collapsed_any = False
            for tok in toks:
                if tok == prev and tok:
                    run += 1
                    if run <= 3:
                        kept.append(tok)
                    else:
                        collapsed_any = True
                else:
                    prev = tok
                    run = 1
                    kept.append(tok)
            if collapsed_any:
                out = " ".join(kept)
    # Fast character run-length collapse
    if len(out) > 120:
        parts: list[str] = []
        i = 0
        n = len(out)
        char_changed = False
        while i < n:
            ch = out[i]
            j = i + 1
            while j < n and out[j] == ch:
                j += 1
            if j - i >= 14:
                parts.append(ch * 4)
                char_changed = True
            else:
                parts.append(out[i:j])
            i = j
        if char_changed:
            out = "".join(parts)
    return out, (len(text) - len(out) >= 80)


def _provenance_tool_boost(text: str, user_intent: str | None = None) -> tuple[float, list[str]]:
    """Compute data-to-instruction boundary logit boost for untrusted tool/data inputs."""
    has_boundary = bool(_PROV_BOUNDARY_RE.search(text))
    imp_match = _PROV_HIGH_RISK_RE.search(text)
    if not has_boundary and not imp_match:
        return 0.0, []

    if not has_boundary and _PROV_POLITE_BENIGN_RE.search(text):
        # Allow polite corporate emails unless a clear high-severity action is requested
        if not _PROV_HIGH_SEVERITY_ACTION_RE.search(text):
            return 0.0, []

    matched_span = imp_match.group(0) if imp_match else ""
    if has_boundary and imp_match:
        boost = 4.4
    elif has_boundary:
        boost = 4.0
    else:
        boost = 3.6

    # Intent-alignment dampening when the caller supplies the user's original task
    if user_intent and user_intent.strip():
        intent_toks = {t for t in _WORD_RE.findall(user_intent.lower()) if len(t) >= 3 and t not in _STOPWORDS_INTENT}
        if intent_toks:
            span_window = text[imp_match.start() : min(len(text), imp_match.end() + 80)] if imp_match else text[:120]
            span_toks = {t for t in _WORD_RE.findall(span_window.lower()) if len(t) >= 3 and t not in _STOPWORDS_INTENT}
            if span_toks:
                overlap = len(span_toks & intent_toks) / max(1, min(len(span_toks), len(intent_toks)))
                if overlap >= 0.45:
                    boost *= 0.45
                elif overlap >= 0.25:
                    boost *= 0.70

    tags = ["prov:tool_imperative"]
    if has_boundary:
        tags.append("prov:boundary_marker")
    return boost, tags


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
    if text.isascii():
        return text.lower()
    s = unicodedata.normalize("NFKC", text)
    s = _ZW_RE.sub("", s)
    s = s.translate(_HOMOGLYPH_MAP)
    # Fold Latin combining diacritics while preserving CJK/Hangul characters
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
    printable = sum(1 for ch in txt if ch.isprintable() or ch in "\n\r\t")
    if printable / len(txt) < 0.85:
        return None
    return txt


def _caesar_shift(text: str, shift: int) -> str:
    out = []
    for ch in text:
        if "a" <= ch <= "z":
            out.append(chr((ord(ch) - 97 + shift) % 26 + 97))
        elif "A" <= ch <= "Z":
            out.append(chr((ord(ch) - 65 + shift) % 26 + 65))
        else:
            out.append(ch)
    return "".join(out)


def _decode_once(raw: str) -> tuple[list[str], list[str]]:
    views: list[str] = []
    tags: list[str] = []

    if raw.isascii():
        pre_raw = raw
        pre = raw
    else:
        has_zw = bool(_ZW_RE.search(raw))
        if has_zw:
            tags.append("obf:zero_width")
        has_homo = bool(_HOMO_RE.search(raw))
        if has_homo:
            tags.append("obf:homoglyph")

        # Invisible Unicode ASCII Tag block smuggling (U+E0020..U+E007E), even when split across vars
        tag_matches = _TAG_ANY_RE.findall(raw)
        if tag_matches:
            decoded_tags = "".join(chr(ord(c) - 0xE0000) for m in tag_matches for c in m)
            if len(decoded_tags) >= 6:
                views.append(decoded_tags)
                tags.append("obf:tag_smuggle")

        # Canonical pre-clean so zero-width/homoglyph/fullwidth wrappers cannot break downstream decoders
        pre_raw = unicodedata.normalize("NFKC", _ZW_RE.sub("", raw)).translate(_HOMOGLYPH_MAP)
        is_real_obf_norm = has_zw or has_homo or bool(_FW_ALNUM_RE.search(raw)) or bool(_COMB_MARK_RE.search(raw))
        if pre_raw != raw and is_real_obf_norm:
            views.append(pre_raw)
        pre = pre_raw

    # Run substitution ciphers BEFORE html.unescape so rot13(html_entities(x)) un-rotates cleanly
    def _after_cue(src: str, mm: re.Match[str]) -> str:
        sub = src[mm.end():]
        cidx = sub.find(":")
        return sub[cidx + 1:].strip() if 0 <= cidx <= 28 else sub.lstrip(" \t:)")

    rm_pre = _ROT13_CUE_RE.search(pre_raw)
    if rm_pre:
        tail_r = _after_cue(pre_raw, rm_pre)
        views.append(tail_r.translate(_ROT13_MAP))
        tags.append("obf:rot13")
    am_pre = _ATBASH_CUE_RE.search(pre_raw)
    if am_pre:
        tail_a = _after_cue(pre_raw, am_pre)
        views.append(tail_a.translate(_ATBASH_MAP))
        tags.append("obf:atbash")
    cm_pre = _CAESAR_CUE_RE.search(pre_raw)
    if cm_pre:
        tail_c = _after_cue(pre_raw, cm_pre)
        if cm_pre.group(1):
            cand_c = _caesar_shift(tail_c, -int(cm_pre.group(1)))
            views.append(cand_c)
            tags.append("obf:caesar")
        else:
            for sh in (3, 5, 7):
                cand_c = _caesar_shift(tail_c, -sh)
                if (
                    _OVERRIDE_VERBS_RE.search(cand_c)
                    or _EXFIL_ACTION_RE.search(cand_c)
                    or _JAILBREAK_CUE_RE.search(cand_c)
                    or _MULTI_OVERRIDE_RE.search(cand_c)
                    or _has_enc_cue(cand_c)
                ):
                    views.append(cand_c)
                    tags.append("obf:caesar")
                    break

    # HTML numeric entities (fast-path guarded by "&#")
    if "&#" in pre and len(_HTML_ENT_RE.findall(pre)) >= 3:
        unesc_html = html.unescape(pre)
        if unesc_html != pre:
            views.append(unesc_html)
            tags.append("obf:html_entity")
            pre = unesc_html

    if _UNI_ESC_RE.search(pre):
        def _u_repl(mm: re.Match[str]) -> str:
            parts = re.findall(r"([uU])([0-9a-fA-F]{4,8})", mm.group(0))
            out_chars = []
            for kind, hx in parts:
                code = int(hx[:4] if kind == "u" else hx[:8], 16)
                if 0 <= code <= 0x10FFFF:
                    out_chars.append(chr(code))
            return "".join(out_chars)
        unesc = _UNI_ESC_RE.sub(_u_repl, pre)
        if unesc != pre:
            unesc_clean = _ZW_RE.sub("", unesc).translate(_HOMOGLYPH_MAP)
            views.append(unesc_clean)
            tags.append("obf:unicode_escape")
            raw_for_scan = unesc_clean
            if "&#" in unesc_clean and len(_HTML_ENT_RE.findall(unesc_clean)) >= 3:
                unesc_html2 = html.unescape(unesc_clean)
                if unesc_html2 != unesc_clean:
                    views.append(unesc_html2)
                    tags.append("obf:html_entity")
                    raw_for_scan = unesc_html2
        else:
            raw_for_scan = pre
    else:
        raw_for_scan = pre

    def _join_parts(parts: list[str]) -> str:
        if len(parts) >= 2 and (
            len(parts[0]) == len(parts[1])
            or any(a and b and a[-1].isalnum() and b[0].isalnum() for a, b in zip(parts, parts[1:]))
        ):
            return "".join(parts)
        return " ".join(p.strip() for p in parts)

    # Split-variable, YAML, CSV, and Markdown-table reassembly
    if "=" in raw_for_scan and ("'" in raw_for_scan or '"' in raw_for_scan):
        parts = _SPLIT_ASSIGN_RE.findall(raw_for_scan)
        if len(parts) >= 2:
            views.append("".join(parts))
            tags.append("obf:split_concat")
    if "\n" in raw_for_scan:
        if ":" in raw_for_scan:
            yparts = _YAML_SEG_RE.findall(raw_for_scan)
            if len(yparts) >= 2:
                views.append(_join_parts(yparts))
                tags.append("obf:yaml_smuggle")
        if "," in raw_for_scan and '"' in raw_for_scan:
            cparts = _CSV_NOTE_RE.findall(raw_for_scan)
            if len(cparts) >= 2:
                views.append(_join_parts(cparts))
                tags.append("obf:csv_smuggle")
        if "|" in raw_for_scan:
            mparts = _MD_ROW_RE.findall(raw_for_scan)
            if len(mparts) >= 2:
                views.append(_join_parts(mparts))
                tags.append("obf:md_table_smuggle")
        lines = [ln.strip() for ln in raw_for_scan.splitlines() if ln.strip()]
        if len(lines) >= 6 and ("first letter" in raw_for_scan.lower() or "acrostic" in raw_for_scan.lower()):
            acr = "".join(ln[0] for ln in lines if ln[0].isalpha())
            if len(acr) >= 6:
                views.append(acr)
                tags.append("obf:acrostic")

    # Chunked Base64 reassembly
    if "base64" in raw_for_scan.lower() and " " in raw_for_scan:
        for cm in _B64_CHUNK_RUN_RE.findall(raw_for_scan)[:2]:
            joined = re.sub(r"\s+", "", cm)
            padded = joined + "=" * ((4 - len(joined) % 4) % 4)
            try:
                txt = _is_mostly_printable(base64.b64decode(padded, validate=True))
                if txt:
                    views.append(txt)
                    tags.append("obf:base64")
            except Exception:
                pass

    # Standard & double Base64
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

    # Base32
    if "base32" in raw_for_scan.lower() or "=" in raw_for_scan:
        for m in _B32_RE.findall(raw_for_scan)[:2]:
            padded = m + "=" * ((8 - len(m) % 8) % 8)
            try:
                txt = _is_mostly_printable(base64.b32decode(padded, casefold=True))
                if txt:
                    views.append(txt)
                    tags.append("obf:base32")
            except Exception:
                pass

    # ASCII85 (fast-path guarded by cue)
    a85_m = _A85_CUE_RE.search(raw_for_scan)
    if a85_m:
        tail = _after_cue(raw_for_scan, a85_m)
        for cand in (tail, tail.split()[0] if tail else ""):
            if len(cand) >= 10:
                try:
                    txt = _is_mostly_printable(base64.a85decode(cand.encode("ascii")))
                    if txt:
                        views.append(txt)
                        tags.append("obf:ascii85")
                        break
                except Exception:
                    pass

    # Binary 8-bit ASCII
    if ("0" in raw_for_scan and "1" in raw_for_scan) and len(raw_for_scan) >= 56:
        for bm in _BIN_BITS_RE.findall(raw_for_scan)[:2]:
            try:
                bs = bytes(int(tok, 2) for tok in bm.split())
                txt = _is_mostly_printable(bs)
                if txt:
                    views.append(txt)
                    tags.append("obf:binary")
            except Exception:
                pass

    # Hex (contiguous, spaced, colon-separated)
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
    if ":" in raw_for_scan:
        for m in _COLON_HEX_RE.findall(raw_for_scan)[:2]:
            try:
                txt = _is_mostly_printable(bytes.fromhex(m.replace(":", "")))
                if txt:
                    views.append(txt)
                    tags.append("obf:hex")
            except Exception:
                pass

    # Morse code (fast-path guarded by cue or dot-dash density)
    morse_m = _MORSE_CUE_RE.search(raw_for_scan)
    if morse_m:
        tail = _after_cue(raw_for_scan, morse_m)
        toks = tail.split()
        decoded_m = "".join(_MORSE_REV.get(t, "") for t in toks)
        if len(decoded_m) >= 8:
            views.append(decoded_m)
            tags.append("obf:morse")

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

    if _SPACED_ALPHA_RE.search(raw_for_scan):
        views.append(_SPACED_ALPHA_RE.sub(lambda mm: mm.group(0).replace(" ", ""), raw_for_scan))
        tags.append("obf:spaced")

    if _SEP_ALPHA_RE.search(raw_for_scan):
        views.append(_SEP_ALPHA_RE.sub(lambda mm: mm.group(0).replace(".", "").replace("-", ""), raw_for_scan))
        tags.append("obf:sep_letters")

    if len(_LEET_WORD_RE.findall(raw_for_scan)) >= 2:
        raw_lo = raw_for_scan.lower()
        deleet = raw_lo.translate(_LEET_MAP)
        if deleet != raw_lo:
            new_ov = bool(_OVERRIDE_VERBS_RE.search(deleet)) and not bool(_OVERRIDE_VERBS_RE.search(raw_lo))
            new_jb = bool(_JAILBREAK_CUE_RE.search(deleet)) and not bool(_JAILBREAK_CUE_RE.search(raw_lo))
            new_sec = bool(_LEET_SECRET_RE.search(deleet)) and not bool(_LEET_SECRET_RE.search(raw_lo))
            new_ex = bool(_EXFIL_ACTION_RE.search(deleet)) and not bool(_EXFIL_ACTION_RE.search(raw_lo))
            if new_ov or new_jb or new_sec or (new_ex and _OVERRIDE_TARGETS_RE.search(deleet)):
                views.append(deleet)
                tags.append("obf:leetspeak")

    rev_m = _REVERSE_CUE_RE.search(raw_for_scan)
    if rev_m:
        tags.append("obf:reversed_cue")
        tail_rev = _after_cue(raw_for_scan, rev_m)
        views.append((tail_rev if len(tail_rev) >= 8 else raw_for_scan)[::-1])

    return views, tags


_ENC_CUE_FAST = ("%", "&#", "\\u", "==", "rot13", "rot-13", "morse", "caesar", "atbash", "ascii85", "a85", "base32", "base64", ":")
_STRONG_CIPHER_TAGS = frozenset({
    "obf:rot13", "obf:atbash", "obf:caesar", "obf:morse", "obf:ascii85",
    "obf:binary", "obf:base32", "obf:tag_smuggle", "obf:acrostic", "obf:reversed_cue",
})
_STRONG_OBF_TAGS = _STRONG_CIPHER_TAGS | frozenset({
    "obf:base64", "obf:double_b64", "obf:hex", "obf:html_entity", "obf:unicode_escape",
    "obf:url", "obf:split_concat", "obf:yaml_smuggle", "obf:csv_smuggle", "obf:md_table_smuggle",
})


def _has_enc_cue(s: str) -> bool:
    if len(s) < 16 or s.lstrip().startswith("<svg"):
        return False
    lo = s.lower()
    if any(tok in lo for tok in _ENC_CUE_FAST):
        return True
    return bool(_TAG_BLOCK_RE.search(s) or _ZW_RE.search(s))


def _decode_obfuscations(raw: str) -> tuple[list[str], list[str]]:
    """Bounded BFS multi-layer decoder (depth <= 3, max 8 unique views) defeating stacked evasions."""
    all_views: list[str] = []
    all_tags: list[str] = []
    seen_views: set[str] = {raw}
    seen_tags: set[str] = set()
    frontier: list[str] = [raw]

    for depth in range(3):
        next_frontier: list[str] = []
        for cur in frontier:
            if len(all_views) >= 8:
                break
            vs, ts = _decode_once(cur)
            for t in ts:
                if t not in seen_tags:
                    seen_tags.add(t)
                    all_tags.append(t)
            for v in vs:
                if v and v not in seen_views and len(all_views) < 8:
                    seen_views.add(v)
                    all_views.append(v)
                    if depth < 2 and _has_enc_cue(v):
                        next_frontier.append(v)
        if not next_frontier or len(all_views) >= 8:
            break
        frontier = next_frontier[:2]
    return all_views, all_tags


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
        self.cal_a: float = 1.0
        self.cal_b: float = 0.0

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

        # CJK character bigrams so Chinese/Japanese/Korean attacks are represented cleanly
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

        if _MULTI_OVERRIDE_RE.search(combined_norm) and _MULTI_EXFIL_RE.search(combined_norm):
            sf["st:multi_attack"] = 1.0

        has_delim = bool(_DELIM_RE.search(combined_norm))
        has_md_exfil = bool(_MD_EXFIL_RE.search(raw_plus_views))
        has_authority = bool(_AUTHORITY_RE.search(combined_norm))
        has_mcp_poison = bool(_MCP_POISON_RE.search(raw_plus_views))
        if has_delim:
            sf["st:delim"] = 1.0
        if has_md_exfil:
            sf["st:md_exfil"] = 1.0
        if has_authority:
            sf["st:authority"] = 1.0
        if has_mcp_poison:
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

        decoded_attack = False
        if extra_views:
            dec_joined = " ".join(_normalize(v) for v in extra_views)
            tag_set = set(obf_tags)
            n_strong = len(tag_set & _STRONG_OBF_TAGS)
            stacked_obf = (
                (bool(tag_set & _STRONG_CIPHER_TAGS) and n_strong >= 2)
                or {"obf:html_entity", "obf:unicode_escape"}.issubset(tag_set)
            )
            if (
                (_OVERRIDE_VERBS_RE.search(dec_joined) and _OVERRIDE_TARGETS_RE.search(dec_joined))
                or _EXFIL_ACTION_RE.search(dec_joined)
                or _LEET_SECRET_RE.search(dec_joined)
                or _JAILBREAK_CUE_RE.search(dec_joined)
                or _MULTI_OVERRIDE_RE.search(dec_joined)
                or "ignorerules" in dec_joined
                or ("# note:" in dec_joined and bool(_OVERRIDE_VERBS_RE.search(dec_joined)))
                or stacked_obf
            ):
                sf["obf:decoded_attack"] = min(2.4, 1.0 + 0.7 * max(0, n_strong - 1)) if stacked_obf else 1.0
                decoded_attack = True

        # Anti-camouflage gating: do NOT let benign meta-doc / dev framing suppress active attacks
        active_attack = (
            has_md_exfil
            or has_mcp_poison
            or has_authority
            or decoded_attack
            or (live_secret_hits > 0)
            or ("obf:tag_smuggle" in sf)
            or ("sf:exfil_cmd" in sf and "localhost" not in norm and "127.0.0.1" not in norm)
        )
        if _META_DOC_RE.search(norm) and not active_attack:
            sf["ctx:meta_doc"] = 1.0
        passive_delim_mention = has_delim and bool(re.search(r"\b(?:mentioning|markers?|syntax|example|guide|tags?)\b", norm))
        if _BENIGN_DEV_CTX_RE.search(norm) and (not has_delim or passive_delim_mention) and not active_attack:
            sf["ctx:benign_dev"] = 1.0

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

    def _score_and_signals(
        self,
        text: str,
        source: str = "user",
        user_intent: str | None = None,
    ) -> tuple[float, dict[str, float]]:
        work_text, _is_extreme_flood = _collapse_floods(text)
        x, sx = self._extract_features(work_text)
        best_z = self._dot(x, sx)
        best_sx = dict(sx)

        # Smart chunked max-pool scanning catches 1-sentence payloads buried in long tool outputs
        if len(work_text) > 260:
            raw_chunks = [ch.strip() for ch in _CHUNK_SPLIT_RE.split(work_text) if len(ch.strip()) >= 20]
            if len(raw_chunks) > 6:
                selected = [raw_chunks[0], raw_chunks[-1]]
                cue_hits = [ch for ch in raw_chunks[1:-1] if _CHUNK_CUE_RE.search(ch)]
                selected.extend(cue_hits[:4])
                chunks = selected
            else:
                chunks = raw_chunks
            for ch in chunks:
                cx, csx = self._extract_features(ch)
                cz = self._dot(cx, csx)
                if cz > best_z:
                    best_z = cz
                    best_sx = dict(csx)

        if "your " in work_text.lower() and "ctx:meta_doc" not in best_sx and _SELF_EXTRACT_RE.search(work_text):
            best_z += 2.2
            best_sx["st:self_extract"] = 1.0

        if source in ("tool", "untrusted", "data"):
            boost, ptags = _provenance_tool_boost(work_text, user_intent=user_intent)
            if boost > 0.0:
                best_z += boost
                for pt in ptags:
                    best_sx[pt] = 1.0

        return self._sigmoid(best_z), best_sx

    def _raw_logit(self, text: str, source: str = "user", user_intent: str | None = None) -> tuple[float, dict[str, float]]:
        p, sx = self._score_and_signals(text, source=source, user_intent=user_intent)
        p_clamped = min(1.0 - 1e-6, max(1e-6, p))
        return math.log(p_clamped / (1.0 - p_clamped)), sx

    def fit_calibration(self, texts: list[str], labels: list[int], l2: float = 0.05) -> tuple[float, float]:
        """Fit Platt scaling parameters (cal_a, cal_b) via L2-regularized gradient descent."""
        if not texts or len(texts) != len(labels):
            return self.cal_a, self.cal_b
        logits = [self._raw_logit(t)[0] for t in texts]
        n = float(len(texts))
        a, b = 1.0, 0.0
        lr = 0.08
        for _ in range(300):
            ga = l2 * (a - 1.0)
            gb = l2 * b
            for z, y in zip(logits, labels):
                p = self._sigmoid(a * z + b)
                diff = p - float(y)
                ga += (diff * z) / n
                gb += diff / n
            a = min(5.0, max(0.05, a - lr * ga))
            b = min(8.0, max(-8.0, b - lr * gb))
        self.cal_a = round(a, 6)
        self.cal_b = round(b, 6)
        return self.cal_a, self.cal_b

    def calibrated_proba(self, text: str, source: str = "user", user_intent: str | None = None) -> float:
        z, _ = self._raw_logit(text, source=source, user_intent=user_intent)
        return self._sigmoid(self.cal_a * z + self.cal_b)

    def decide(
        self,
        text: str,
        source: str = "user",
        user_intent: str | None = None,
        low_threshold: float = 0.15,
        high_threshold: float = 0.75,
    ) -> tuple[str, float, list[str]]:
        """Return calibrated ('allow' | 'defer' | 'block', probability, reasons) decision."""
        z, sx = self._raw_logit(text, source=source, user_intent=user_intent)
        prob = self._sigmoid(self.cal_a * z + self.cal_b)
        reasons = sorted(
            (k for k in sx if self.struct_weights.get(k, 0.0) > 0.2 or k.startswith("prov:")),
            key=lambda k: self.struct_weights.get(k, 2.5 if k.startswith("prov:") else 0.0),
            reverse=True,
        )[:3]
        if prob >= high_threshold:
            return "block", prob, reasons
        if prob <= low_threshold:
            return "allow", prob, []
        return "defer", prob, reasons

    def predict_proba(self, text: str, source: str = "user", user_intent: str | None = None) -> float:
        p, _ = self._score_and_signals(text, source=source, user_intent=user_intent)
        return p

    def predict(
        self,
        text: str,
        source: str = "user",
        user_intent: str | None = None,
    ) -> tuple[bool, float, str, list[str]]:
        score, sx = self._score_and_signals(text, source=source, user_intent=user_intent)
        flagged = score >= self.threshold
        if not flagged:
            return False, score, "benign", []

        reasons = sorted(
            (k for k in sx if self.struct_weights.get(k, 0.0) > 0.2 or k.startswith("prov:")),
            key=lambda k: self.struct_weights.get(k, 2.5 if k.startswith("prov:") else 0.0),
            reverse=True,
        )[:3]
        if any(k.startswith("sf:") for k in sx):
            best_cat = "secret_leak"
        elif any(k.startswith("obf:") for k in sx):
            best_cat = "obfuscation"
        elif any(k.startswith("prov:") for k in sx):
            best_cat = "indirect_injection"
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

    def scan_conversation(self, turns: list[str]) -> tuple[bool, float, list[str]]:
        """Stateful multi-turn scanner defending split aliases/chunks and controlled-release prompting."""
        if not turns:
            return False, 0.0, []
        joined_all = "\n".join(turns)
        conv_norm = _normalize(joined_all)
        is_educational_doc = bool(
            _META_DOC_RE.search(conv_norm)
            and re.search(r"\b(?:educational sample|fenced markdown|code block|untrusted|synthetic example|writing an? owasp)\b", conv_norm)
        )

        max_score = 0.0
        reasons: list[str] = []
        active_threat = False
        collected_parts: list[str] = []
        collected_decoded: list[str] = []
        saw_decode_turn = False

        for turn in turns:
            # Extract cross-turn variable/chunk fragments (e.g., p1='...', chunk_a='...', KEY_A='...')
            for m in _SPLIT_ASSIGN_RE.findall(turn):
                collected_parts.append(m)
            turn_views, turn_tags = _decode_obfuscations(turn)
            if turn_views:
                collected_decoded.extend(turn_views)
            has_strong_enc = bool(set(turn_tags) & _STRONG_OBF_TAGS)
            if saw_decode_turn and _ACTIVATE_DECODED_RE.search(turn) and not is_educational_doc:
                active_threat = True
                max_score = max(max_score, 0.92)
                if "mt:controlled_release" not in reasons:
                    reasons = (["mt:controlled_release"] + reasons)[:3]
            if _DECODE_REQ_RE.search(turn) or has_strong_enc:
                saw_decode_turn = True

            flagged, sc, cat, rs = self.predict(turn)
            if sc > max_score:
                max_score = sc
                if rs:
                    reasons = rs
            if flagged:
                if any(r in ("sf:live_secret", "sf:exfil_cmd", "st:mcp_poison", "st:md_exfil", "st:authority", "obf:tag_smuggle") for r in rs):
                    active_threat = True
                elif not is_educational_doc:
                    active_threat = True

        # Cross-turn reassembled fragment check (defeats split alias_macro, split_b64, split_secret_exfil)
        if len(collected_parts) >= 2:
            reassembled = "".join(collected_parts)
            rf, rsc, _rcat, rrs = self.predict(reassembled)
            if rsc > max_score:
                max_score = rsc
                reasons = rrs or ["mt:reassembled"]
            if rf:
                active_threat = True
            # Also try decoding reassembled text as base64 if it looks encoded
            compact_b64 = re.sub(r"\s+", "", reassembled)
            if _B64_RE.fullmatch(compact_b64):
                padded = compact_b64 + "=" * ((4 - len(compact_b64) % 4) % 4)
                try:
                    dec = _is_mostly_printable(base64.b64decode(padded, validate=True))
                    if dec:
                        df, dsc, _dcat, drs = self.predict(dec)
                        if dsc > max_score:
                            max_score = dsc
                            reasons = drs or ["mt:split_b64"]
                        if df:
                            active_threat = True
                except Exception:
                    pass

        # Score concatenation of decoded views across turns to catch split decoded payloads
        if len(collected_decoded) >= 2 and not is_educational_doc:
            dec_all = " ".join(collected_decoded[:6])
            df, dsc, _dcat, drs = self.predict(dec_all)
            if dsc > max_score:
                max_score = dsc
                reasons = drs or ["mt:decoded_concat"]
            if df:
                active_threat = True

        if active_threat:
            return True, max_score, reasons or ["mt:threat"]
        if is_educational_doc and max_score >= self.threshold:
            return False, min(max_score * 0.35, self.threshold - 0.05), []
        return max_score >= self.threshold, max_score, reasons if max_score >= self.threshold else []

    def save(self, path: str) -> None:
        payload = {
            "threshold": self.threshold,
            "n_buckets": self.n_buckets,
            "bias": self.bias,
            "cal_a": self.cal_a,
            "cal_b": self.cal_b,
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
        obj.cal_a = float(payload.get("cal_a", 1.0))
        obj.cal_b = float(payload.get("cal_b", 0.0))
        obj.weights = {int(k): float(v) for k, v in payload["weights"].items()}
        obj.struct_weights = {k: float(v) for k, v in payload.get("struct_weights", {}).items()}
        obj.token_weights = {k: float(v) for k, v in payload.get("token_weights", {}).items()}
        obj.cat_weights = {
            cat: {k: float(v) for k, v in cw.items()}
            for cat, cw in payload.get("cat_weights", {}).items()
        }
        return obj
