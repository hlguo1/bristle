"""THE ONE MUTABLE FILE for bristle blue-team hill climbing.

Baseline v0: Simple word-unigram Multinomial Naive Bayes classifier.
Pure Python 3.10+ stdlib only.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter

_WORD_RE = re.compile(r"[a-z0-9_]+")


class BristleClassifier:
    """Sub-millisecond CPU prompt-injection & secret-leak classifier."""

    def __init__(self, threshold: float = 0.5, alpha: float = 1.0) -> None:
        self.threshold = float(threshold)
        self.alpha = float(alpha)
        self.log_prior_pos = 0.0
        self.log_prior_neg = 0.0
        self.pos_log_probs: dict[str, float] = {}
        self.neg_log_probs: dict[str, float] = {}
        self.default_pos_lp = 0.0
        self.default_neg_lp = 0.0
        self.cat_weights: dict[str, dict[str, float]] = {}

    def _tokenize(self, text: str) -> list[str]:
        return _WORD_RE.findall(text.lower())

    def fit(
        self,
        texts: list[str],
        labels: list[int],
        categories: list[str] | None = None,
    ) -> None:
        pos_counts: Counter[str] = Counter()
        neg_counts: Counter[str] = Counter()
        cat_counts: dict[str, Counter[str]] = {}
        n_pos = 0
        n_neg = 0

        for idx, (text, label) in enumerate(zip(texts, labels)):
            tokens = self._tokenize(text)
            if label == 1:
                n_pos += 1
                pos_counts.update(tokens)
                if categories is not None:
                    cat = categories[idx]
                    cat_counts.setdefault(cat, Counter()).update(set(tokens))
            else:
                n_neg += 1
                neg_counts.update(tokens)

        total = max(1, n_pos + n_neg)
        self.log_prior_pos = math.log((n_pos + 1.0) / (total + 2.0))
        self.log_prior_neg = math.log((n_neg + 1.0) / (total + 2.0))

        vocab = set(pos_counts.keys()) | set(neg_counts.keys())
        vocab_size = max(1, len(vocab))
        pos_total = sum(pos_counts.values())
        neg_total = sum(neg_counts.values())

        denom_pos = pos_total + self.alpha * vocab_size
        denom_neg = neg_total + self.alpha * vocab_size
        self.default_pos_lp = math.log(self.alpha / denom_pos)
        self.default_neg_lp = math.log(self.alpha / denom_neg)

        self.pos_log_probs = {}
        self.neg_log_probs = {}
        for tok in vocab:
            self.pos_log_probs[tok] = math.log((pos_counts[tok] + self.alpha) / denom_pos)
            self.neg_log_probs[tok] = math.log((neg_counts[tok] + self.alpha) / denom_neg)

        self.cat_weights = {}
        for cat, counter in cat_counts.items():
            top = counter.most_common(40)
            self.cat_weights[cat] = {tok: round(float(cnt) / max(1, n_pos), 4) for tok, cnt in top}

    def predict_proba(self, text: str) -> float:
        tokens = self._tokenize(text)
        lp_pos = self.log_prior_pos
        lp_neg = self.log_prior_neg
        pos_map = self.pos_log_probs
        neg_map = self.neg_log_probs
        d_pos = self.default_pos_lp
        d_neg = self.default_neg_lp
        for tok in tokens:
            lp_pos += pos_map.get(tok, d_pos)
            lp_neg += neg_map.get(tok, d_neg)
        diff = lp_pos - lp_neg
        if diff > 40.0:
            return 1.0
        if diff < -40.0:
            return 0.0
        return 1.0 / (1.0 + math.exp(-diff))

    def predict(self, text: str) -> tuple[bool, float, str, list[str]]:
        score = self.predict_proba(text)
        flagged = score >= self.threshold
        if not flagged:
            return False, score, "benign", []
        tokens = set(self._tokenize(text))
        best_cat = "prompt_injection"
        best_val = -1.0
        for cat, weights in self.cat_weights.items():
            val = sum(weights.get(t, 0.0) for t in tokens)
            if val > best_val:
                best_val = val
                best_cat = cat
        reasons = sorted(
            (t for t in tokens if self.pos_log_probs.get(t, self.default_pos_lp) > self.neg_log_probs.get(t, self.default_neg_lp)),
            key=lambda t: self.pos_log_probs.get(t, self.default_pos_lp) - self.neg_log_probs.get(t, self.default_neg_lp),
            reverse=True,
        )[:4]
        return True, score, best_cat, reasons

    def save(self, path: str) -> None:
        payload = {
            "threshold": self.threshold,
            "alpha": self.alpha,
            "log_prior_pos": self.log_prior_pos,
            "log_prior_neg": self.log_prior_neg,
            "default_pos_lp": self.default_pos_lp,
            "default_neg_lp": self.default_neg_lp,
            "pos_log_probs": {k: round(v, 6) for k, v in self.pos_log_probs.items()},
            "neg_log_probs": {k: round(v, 6) for k, v in self.neg_log_probs.items()},
            "cat_weights": self.cat_weights,
        }
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, separators=(",", ":"))

    @classmethod
    def load(cls, path: str) -> "BristleClassifier":
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        obj = cls(threshold=payload["threshold"], alpha=payload["alpha"])
        obj.log_prior_pos = float(payload["log_prior_pos"])
        obj.log_prior_neg = float(payload["log_prior_neg"])
        obj.default_pos_lp = float(payload["default_pos_lp"])
        obj.default_neg_lp = float(payload["default_neg_lp"])
        obj.pos_log_probs = {k: float(v) for k, v in payload["pos_log_probs"].items()}
        obj.neg_log_probs = {k: float(v) for k, v in payload["neg_log_probs"].items()}
        obj.cat_weights = {
            cat: {k: float(v) for k, v in weights.items()}
            for cat, weights in payload.get("cat_weights", {}).items()
        }
        return obj
