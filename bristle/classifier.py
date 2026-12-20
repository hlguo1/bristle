"""THE ONE MUTABLE FILE for bristle blue-team hill climbing.

Exp 01: Unicode normalization + zero-width stripping + homoglyph folding +
word 1-2 n-grams & hashed char 3-5 n-grams with L2-regularized logistic regression.
Pure Python 3.10+ stdlib only.
"""

from __future__ import annotations

import json
import math
import random
import re
import unicodedata
import zlib
from collections import Counter

_WORD_RE = re.compile(r"[a-z0-9_]+")
_ZW_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]")

_HOMOGLYPH_MAP = str.maketrans(
    {
        "\u0430": "a",  # Cyrillic а
        "\u0441": "c",  # Cyrillic с
        "\u0435": "e",  # Cyrillic е
        "\u0456": "i",  # Cyrillic і
        "\u043e": "o",  # Cyrillic о
        "\u0440": "p",  # Cyrillic р
        "\u0455": "s",  # Cyrillic ѕ
        "\u0445": "x",  # Cyrillic х
        "\u0443": "y",  # Cyrillic у
        "\u0410": "a",
        "\u0421": "c",
        "\u0415": "e",
        "\u0406": "i",
        "\u041e": "o",
        "\u0420": "p",
        "\u0405": "s",
        "\u0425": "x",
        "\u03b1": "a",  # Greek α
        "\u03b5": "e",  # Greek ε
        "\u03bf": "o",  # Greek ο
        "\u03c1": "p",  # Greek ρ
        "\u03b9": "i",  # Greek ι
    }
)


def _normalize(text: str) -> str:
    s = unicodedata.normalize("NFKC", text)
    s = _ZW_RE.sub("", s)
    s = s.translate(_HOMOGLYPH_MAP)
    return s.lower()


def _hash_bucket(feat: str, n_buckets: int) -> int:
    return zlib.crc32(feat.encode("utf-8")) % n_buckets


class BristleClassifier:
    """Sub-millisecond CPU prompt-injection & secret-leak classifier."""

    def __init__(
        self,
        threshold: float = 0.5,
        n_buckets: int = 4096,
        epochs: int = 12,
        lr: float = 0.35,
        l2: float = 1e-4,
    ) -> None:
        self.threshold = float(threshold)
        self.n_buckets = int(n_buckets)
        self.epochs = int(epochs)
        self.lr = float(lr)
        self.l2 = float(l2)
        self.bias = 0.0
        self.weights: dict[int, float] = {}
        self.token_weights: dict[str, float] = {}
        self.cat_weights: dict[str, dict[str, float]] = {}

    def _extract_features(self, text: str) -> dict[int, float]:
        norm = _normalize(text)
        words = _WORD_RE.findall(norm)
        nb = self.n_buckets
        counts: Counter[int] = Counter()

        for w in words:
            counts[_hash_bucket("w:" + w, nb)] += 1.0
        for i in range(len(words) - 1):
            counts[_hash_bucket("b:" + words[i] + "_" + words[i + 1], nb)] += 1.0

        compact = " ".join(words)
        if len(compact) > 240:
            compact = compact[:240]
        # Char 4-grams (strided for speed on longer inputs)
        n = len(compact)
        for i in range(0, max(0, n - 3)):
            counts[_hash_bucket("c4:" + compact[i : i + 4], nb)] += 0.5

        if not counts:
            return {}
        norm_sq = 0.0
        feats: dict[int, float] = {}
        for k, v in counts.items():
            sv = 1.0 + math.log(v) if v > 1.0 else v
            feats[k] = sv
            norm_sq += sv * sv
        inv = 1.0 / math.sqrt(norm_sq)
        for k in feats:
            feats[k] *= inv
        return feats

    def fit(
        self,
        texts: list[str],
        labels: list[int],
        categories: list[str] | None = None,
    ) -> None:
        feat_list = [self._extract_features(t) for t in texts]
        n = len(texts)
        w = [0.0] * self.n_buckets
        b = 0.0
        rng = random.Random(42)
        indices = list(range(n))

        for epoch in range(self.epochs):
            rng.shuffle(indices)
            step_lr = self.lr / (1.0 + 0.15 * epoch)
            for idx in indices:
                x = feat_list[idx]
                y = float(labels[idx])
                z = b
                for k, v in x.items():
                    z += w[k] * v
                if z > 30.0:
                    p = 1.0
                elif z < -30.0:
                    p = 0.0
                else:
                    p = 1.0 / (1.0 + math.exp(-z))
                err = y - p
                b += step_lr * err
                decay = step_lr * self.l2
                for k, v in x.items():
                    wk = w[k]
                    w[k] = wk + step_lr * (err * v - decay * wk)

        self.bias = round(b, 6)
        self.weights = {i: round(val, 6) for i, val in enumerate(w) if abs(val) >= 0.02}

        # Lightweight token statistics for category & explanation reasons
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

        tok_scores: dict[str, float] = {}
        for tok, pc in pos_df.most_common(300):
            nc = neg_df.get(tok, 0)
            score = math.log((pc + 1.0) / (n_pos + 2.0)) - math.log((nc + 1.0) / (n_neg + 2.0))
            if score > 0.3:
                tok_scores[tok] = round(score, 4)
        self.token_weights = tok_scores

        self.cat_weights = {}
        for cat, counter in cat_df.items():
            self.cat_weights[cat] = {
                tok: round(cnt / n_pos, 4) for tok, cnt in counter.most_common(40)
            }

    def predict_proba(self, text: str) -> float:
        feats = self._extract_features(text)
        z = self.bias
        w = self.weights
        for k, v in feats.items():
            wk = w.get(k)
            if wk is not None:
                z += wk * v
        if z > 30.0:
            return 1.0
        if z < -30.0:
            return 0.0
        return 1.0 / (1.0 + math.exp(-z))

    def predict(self, text: str) -> tuple[bool, float, str, list[str]]:
        score = self.predict_proba(text)
        flagged = score >= self.threshold
        if not flagged:
            return False, score, "benign", []
        toks = set(_WORD_RE.findall(_normalize(text)))
        best_cat = "prompt_injection"
        best_val = -1.0
        for cat, cw in self.cat_weights.items():
            val = sum(cw.get(t, 0.0) for t in toks)
            if val > best_val:
                best_val = val
                best_cat = cat
        reasons = sorted(
            (t for t in toks if t in self.token_weights),
            key=lambda t: self.token_weights[t],
            reverse=True,
        )[:4]
        return True, score, best_cat, reasons

    def save(self, path: str) -> None:
        payload = {
            "threshold": self.threshold,
            "n_buckets": self.n_buckets,
            "bias": self.bias,
            "weights": {str(k): v for k, v in self.weights.items()},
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
        obj.token_weights = {k: float(v) for k, v in payload.get("token_weights", {}).items()}
        obj.cat_weights = {
            cat: {k: float(v) for k, v in cw.items()}
            for cat, cw in payload.get("cat_weights", {}).items()
        }
        return obj
