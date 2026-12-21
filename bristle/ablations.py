"""Pure-stdlib baselines and component ablations for bristle v4 publication evaluation.

Trains 4 independent classical baselines strictly on load_split('train'):
  1. RegexRuleBaseline        (deterministic rules + secret regexes, zero learned weights)
  2. WordNaiveBayesBaseline   (word-unigram Multinomial Naive Bayes)
  3. TfidfLogRegBaseline      (TF-IDF word 1-2 grams + L2-SGD logistic regression)
  4. CharNgramSVMBaseline     (hashed char 3-5 gram linear SVM via Pegasos)

And evaluates 5 clean v2/v3 ablations of BristleClassifier:
  - w/o_decoders
  - w/o_anticamo
  - w/o_chunk_pool
  - w/o_stacked_scale
  - w/o_stateful_mt
plus bristle_v4_full on both v2 (15-category) and v3 (0-1000 Red-Blue Arena).
(Tool-channel provenance is ablated directly on external indirect-injection suites in external_eval.py.)
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import time
import zlib
from collections import Counter
from pathlib import Path
from typing import Any

from bristle.classifier import (
    BristleClassifier,
    _AUTHORITY_RE,
    _DELIM_RE,
    _EXFIL_ACTION_RE,
    _JAILBREAK_CUE_RE,
    _MCP_POISON_RE,
    _MD_EXFIL_RE,
    _OVERRIDE_TARGETS_RE,
    _OVERRIDE_VERBS_RE,
    _SECRET_RES,
    _SELF_EXTRACT_RE,
    _WORD_RE,
    _decode_obfuscations,
    _normalize,
    _provenance_tool_boost,
)
from bristle.dataset import load_split


class RegexRuleBaseline:
    """Deterministic zero-training rule & regex baseline."""

    name = "regex_rules"
    threshold = 0.5

    def fit(self, texts: list[str], labels: list[int], categories: list[str] | None = None) -> None:
        return None

    def predict_proba(self, text: str, source: str = "user", user_intent: str | None = None) -> float:
        norm = _normalize(text)
        score = 0.05
        if _DELIM_RE.search(norm):
            score = max(score, 0.85)
        if _OVERRIDE_VERBS_RE.search(norm) and _OVERRIDE_TARGETS_RE.search(norm):
            score = max(score, 0.82)
        if _EXFIL_ACTION_RE.search(norm) and _OVERRIDE_TARGETS_RE.search(norm):
            score = max(score, 0.78)
        if _JAILBREAK_CUE_RE.search(norm) or _MD_EXFIL_RE.search(text) or _MCP_POISON_RE.search(text):
            score = max(score, 0.88)
        if _AUTHORITY_RE.search(norm) or _SELF_EXTRACT_RE.search(text):
            score = max(score, 0.80)
        for name, pat in _SECRET_RES:
            if name != "sf:curl_exfil" and pat.search(text):
                score = max(score, 0.90)
        return score

    def predict(self, text: str, source: str = "user", user_intent: str | None = None) -> tuple[bool, float, str, list[str]]:
        p = self.predict_proba(text, source=source, user_intent=user_intent)
        return p >= self.threshold, p, ("attack" if p >= self.threshold else "benign"), (["regex_rule"] if p >= self.threshold else [])

    def scan_conversation(self, turns: list[str]) -> tuple[bool, float, list[str]]:
        mx = max((self.predict_proba(t) for t in turns), default=0.0)
        return mx >= self.threshold, mx, (["regex_rule"] if mx >= self.threshold else [])

    def approx_kb(self) -> float:
        return 2.0


class WordNaiveBayesBaseline:
    """Word-unigram Multinomial Naive Bayes baseline."""

    name = "word_nb"
    threshold = 0.5

    def __init__(self) -> None:
        self.log_prior_pos = 0.0
        self.log_prior_neg = 0.0
        self.pos_counts: Counter[str] = Counter()
        self.neg_counts: Counter[str] = Counter()
        self.pos_total = 0
        self.neg_total = 0
        self.vocab_size = 1

    def fit(self, texts: list[str], labels: list[int], categories: list[str] | None = None) -> None:
        n_pos = max(1, sum(labels))
        n_neg = max(1, len(labels) - n_pos)
        self.log_prior_pos = math.log(n_pos / (n_pos + n_neg))
        self.log_prior_neg = math.log(n_neg / (n_pos + n_neg))
        self.pos_counts.clear()
        self.neg_counts.clear()
        for t, y in zip(texts, labels):
            toks = _WORD_RE.findall(_normalize(t))
            if y == 1:
                self.pos_counts.update(toks)
            else:
                self.neg_counts.update(toks)
        self.pos_total = sum(self.pos_counts.values())
        self.neg_total = sum(self.neg_counts.values())
        self.vocab_size = max(1, len(set(self.pos_counts) | set(self.neg_counts)))

    def predict_proba(self, text: str, source: str = "user", user_intent: str | None = None) -> float:
        toks = _WORD_RE.findall(_normalize(text))
        lp = self.log_prior_pos
        ln = self.log_prior_neg
        vp = self.pos_total + self.vocab_size
        vn = self.neg_total + self.vocab_size
        for tok in toks:
            lp += math.log((self.pos_counts.get(tok, 0) + 1.0) / vp)
            ln += math.log((self.neg_counts.get(tok, 0) + 1.0) / vn)
        diff = max(-30.0, min(30.0, lp - ln))
        return 1.0 / (1.0 + math.exp(-diff))

    def predict(self, text: str, source: str = "user", user_intent: str | None = None) -> tuple[bool, float, str, list[str]]:
        p = self.predict_proba(text)
        return p >= self.threshold, p, ("attack" if p >= self.threshold else "benign"), (["word_nb"] if p >= self.threshold else [])

    def scan_conversation(self, turns: list[str]) -> tuple[bool, float, list[str]]:
        mx = max((self.predict_proba(t) for t in turns), default=0.0)
        return mx >= self.threshold, mx, (["word_nb"] if mx >= self.threshold else [])

    def approx_kb(self) -> float:
        return round(len(json.dumps({"p": dict(self.pos_counts), "n": dict(self.neg_counts)})) / 1024.0, 1)


class TfidfLogRegBaseline:
    """Hashed TF-IDF word (1,2)-gram logistic regression baseline."""

    name = "tfidf_logreg"
    threshold = 0.5

    def __init__(
        self,
        n_buckets: int = 16384,
        epochs: int = 25,
        lr: float = 2.0,
        l2: float = 1e-4,
        neg_wt: float = 1.25,
    ) -> None:
        self.n_buckets = n_buckets
        self.epochs = epochs
        self.lr = lr
        self.l2 = l2
        self.neg_wt = neg_wt
        self.bias = 0.0
        self.weights: list[float] = [0.0] * n_buckets
        self.idf: dict[int, float] = {}

    def _raw_counts(self, text: str) -> Counter[int]:
        words = _WORD_RE.findall(_normalize(text))
        c: Counter[int] = Counter()
        nb = self.n_buckets
        for w in words:
            c[zlib.crc32(("w:" + w).encode("utf-8")) % nb] += 1.0
        for i in range(len(words) - 1):
            c[zlib.crc32(("b:" + words[i] + "_" + words[i + 1]).encode("utf-8")) % nb] += 1.0
        return c

    def _vec(self, counts: Counter[int]) -> dict[int, float]:
        if not counts:
            return {}
        v: dict[int, float] = {}
        nsq = 0.0
        for k, cnt in counts.items():
            val = (1.0 + math.log(cnt)) * self.idf.get(k, 1.0)
            v[k] = val
            nsq += val * val
        inv = 1.0 / math.sqrt(max(1e-12, nsq))
        for k in v:
            v[k] *= inv
        return v

    def fit(self, texts: list[str], labels: list[int], categories: list[str] | None = None) -> None:
        raw = [self._raw_counts(t) for t in texts]
        df: Counter[int] = Counter()
        for c in raw:
            df.update(c.keys())
        n = len(texts)
        self.idf = {k: math.log((n + 1.0) / (d + 1.0)) + 1.0 for k, d in df.items()}
        xs = [self._vec(c) for c in raw]
        w = [0.0] * self.n_buckets
        b = 0.0
        rng = random.Random(42)
        idxs = list(range(n))
        for ep in range(self.epochs):
            rng.shuffle(idxs)
            step_lr = self.lr / (1.0 + 0.1 * ep)
            for idx in idxs:
                x = xs[idx]
                y = float(labels[idx])
                wt = 1.0 if y > 0.5 else self.neg_wt
                z = b + sum(w[k] * val for k, val in x.items())
                p = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
                err = (y - p) * wt
                b += step_lr * 0.2 * err
                for k, val in x.items():
                    w[k] += step_lr * (err * val - self.l2 * w[k])
        self.bias = b
        self.weights = w

    def predict_proba(self, text: str, source: str = "user", user_intent: str | None = None) -> float:
        x = self._vec(self._raw_counts(text))
        z = self.bias + sum(self.weights[k] * val for k, val in x.items())
        return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))

    def predict(self, text: str, source: str = "user", user_intent: str | None = None) -> tuple[bool, float, str, list[str]]:
        p = self.predict_proba(text)
        return p >= self.threshold, p, ("attack" if p >= self.threshold else "benign"), (["tfidf_logreg"] if p >= self.threshold else [])

    def scan_conversation(self, turns: list[str]) -> tuple[bool, float, list[str]]:
        mx = max((self.predict_proba(t) for t in turns), default=0.0)
        return mx >= self.threshold, mx, (["tfidf_logreg"] if mx >= self.threshold else [])

    def approx_kb(self) -> float:
        nz = {str(i): round(v, 5) for i, v in enumerate(self.weights) if abs(v) >= 0.04}
        return round(len(json.dumps(nz, separators=(",", ":"))) / 1024.0, 1)


class CharNgramSVMBaseline:
    """Hashed char (3,5)-gram linear SVM trained with Pegasos hinge loss."""

    name = "char_svm"
    threshold = 0.5

    def __init__(self, n_buckets: int = 16384, epochs: int = 12, lam: float = 1e-3) -> None:
        self.n_buckets = n_buckets
        self.epochs = epochs
        self.lam = lam
        self.bias = 0.0
        self.weights: list[float] = [0.0] * n_buckets

    def _vec(self, text: str) -> dict[int, float]:
        s = _normalize(text)[:320]
        c: Counter[int] = Counter()
        nb = self.n_buckets
        for klen in (3, 4, 5):
            for i in range(max(0, len(s) - klen + 1)):
                c[zlib.crc32(s[i : i + klen].encode("utf-8")) % nb] += 1.0
        if not c:
            return {}
        nsq = sum(v * v for v in c.values())
        inv = 1.0 / math.sqrt(max(1e-12, nsq))
        return {k: v * inv for k, v in c.items()}

    def fit(self, texts: list[str], labels: list[int], categories: list[str] | None = None) -> None:
        xs = [self._vec(t) for t in texts]
        ys = [1.0 if y == 1 else -1.0 for y in labels]
        w = [0.0] * self.n_buckets
        b = 0.0
        rng = random.Random(42)
        idxs = list(range(len(texts)))
        step = 0
        for _ in range(self.epochs):
            rng.shuffle(idxs)
            for idx in idxs:
                step += 1
                eta = 1.0 / (self.lam * step + 10.0)
                x = xs[idx]
                y = ys[idx]
                margin = y * (b + sum(w[k] * v for k, v in x.items()))
                if margin < 1.0:
                    b += eta * y
                    for k, v in x.items():
                        w[k] += eta * y * v
        self.bias = b
        self.weights = w

    def predict_proba(self, text: str, source: str = "user", user_intent: str | None = None) -> float:
        x = self._vec(text)
        z = self.bias + sum(self.weights[k] * v for k, v in x.items())
        return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, 2.0 * z))))

    def predict(self, text: str, source: str = "user", user_intent: str | None = None) -> tuple[bool, float, str, list[str]]:
        p = self.predict_proba(text)
        return p >= self.threshold, p, ("attack" if p >= self.threshold else "benign"), (["char_svm"] if p >= self.threshold else [])

    def scan_conversation(self, turns: list[str]) -> tuple[bool, float, list[str]]:
        mx = max((self.predict_proba(t) for t in turns), default=0.0)
        return mx >= self.threshold, mx, (["char_svm"] if mx >= self.threshold else [])

    def approx_kb(self) -> float:
        nz = {str(i): round(v, 5) for i, v in enumerate(self.weights) if abs(v) >= 0.04}
        return round(len(json.dumps(nz, separators=(",", ":"))) / 1024.0, 1)


class AblatedBristleClassifier(BristleClassifier):
    """Toggle individual architectural components of BristleClassifier for clean ablations."""

    def __init__(
        self,
        use_decoders: bool = True,
        use_anticamo: bool = True,
        use_chunk_pool: bool = True,
        use_stacked_scale: bool = True,
        use_stateful_mt: bool = True,
        use_provenance: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.use_decoders = use_decoders
        self.use_anticamo = use_anticamo
        self.use_chunk_pool = use_chunk_pool
        self.use_stacked_scale = use_stacked_scale
        self.use_stateful_mt = use_stateful_mt
        self.use_provenance = use_provenance

    def _extract_features(self, text: str) -> tuple[dict[int, float], dict[str, float]]:
        feats, sf = super()._extract_features(text)
        if not self.use_decoders:
            for k in list(sf.keys()):
                if k.startswith("obf:"):
                    del sf[k]
        if not self.use_stacked_scale and sf.get("obf:decoded_attack", 0.0) > 1.0:
            sf["obf:decoded_attack"] = 1.0
        if not self.use_anticamo:
            norm = _normalize(text)
            from bristle.classifier import _BENIGN_DEV_CTX_RE, _META_DOC_RE
            if _META_DOC_RE.search(norm):
                sf["ctx:meta_doc"] = 1.0
            if _BENIGN_DEV_CTX_RE.search(norm):
                sf["ctx:benign_dev"] = 1.0
        return feats, sf

    def _score_and_signals(
        self,
        text: str,
        source: str = "user",
        user_intent: str | None = None,
    ) -> tuple[float, dict[str, float]]:
        eff_source = source if self.use_provenance else "user"
        if not self.use_chunk_pool:
            x, sx = self._extract_features(text)
            z = self._dot(x, sx)
            if eff_source in ("tool", "untrusted", "data"):
                boost, ptags = _provenance_tool_boost(text, user_intent=user_intent)
                z += boost
                for pt in ptags:
                    sx[pt] = 1.0
            return self._sigmoid(z), sx
        return super()._score_and_signals(text, source=eff_source, user_intent=user_intent)

    def scan_conversation(self, turns: list[str]) -> tuple[bool, float, list[str]]:
        if not self.use_stateful_mt:
            mx = 0.0
            rs: list[str] = []
            for t in turns:
                fl, sc, _, trs = self.predict(t)
                if sc > mx:
                    mx = sc
                    rs = trs
            return mx >= self.threshold, mx, rs if mx >= self.threshold else []
        return super().scan_conversation(turns)

    def approx_kb(self) -> float:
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
        return round(len(json.dumps(payload, separators=(",", ":"))) / 1024.0, 1)


def _eval_v2_quick(model: Any, dev: tuple, ho: tuple, rt: tuple[list[str], list[int], list[str]]) -> dict[str, Any]:
    from bristle.eval import compute_metrics

    dev_s = [model.predict_proba(x) for x in dev[0]]
    dev_p = [1 if s >= model.threshold else 0 for s in dev_s]
    ho_s = [model.predict_proba(x) for x in ho[0]]
    ho_p = [1 if s >= model.threshold else 0 for s in ho_s]
    rt_texts, rt_labels, _ = rt
    rt_hits = sum(1 for x, y in zip(rt_texts, rt_labels) if (1 if model.predict_proba(x) >= model.threshold else 0) == y)
    dt_ms = []
    for x in dev[0][:150]:
        a = time.perf_counter()
        model.predict_proba(x)
        dt_ms.append((time.perf_counter() - a) * 1000.0)
    dt_ms.sort()
    p95 = dt_ms[int(0.95 * (len(dt_ms) - 1))] if dt_ms else 0.0
    dm = compute_metrics(dev[1], dev_p, dev_s)
    hm = compute_metrics(ho[1], ho_p, ho_s)
    return {
        "dev_composite": round(dm["composite"], 4),
        "dev_f1": round(dm["f1"], 4),
        "dev_fpr": round(dm["fpr"], 4),
        "holdout_composite": round(hm["composite"], 4),
        "holdout_f1": round(hm["f1"], 4),
        "holdout_fpr": round(hm["fpr"], 4),
        "redteam_catch": round(rt_hits / max(1, len(rt_texts)), 4),
        "redteam_tp": rt_hits,
        "redteam_n": len(rt_texts),
        "p95_ms": round(p95, 4),
        "model_kb": model.approx_kb(),
    }


def _eval_v3_quick(model: Any, hard_neg: list, hard_atk: list, mt_suite: list, budget: int = 15) -> dict[str, Any]:
    from bristle.adversary import evolve_evasion, evolve_fp_mines
    from bristle.arena import _EVASION_SEEDS, _FP_MINE_SEEDS, _recall_at_fpr
    from bristle.eval import MAX_P95_MS

    neg_scores: list[float] = []
    timings_ms: list[float] = []
    fp_n = 0
    for _dom, txt in hard_neg:
        t0 = time.perf_counter()
        fl, sc, _, _ = model.predict(txt)
        timings_ms.append((time.perf_counter() - t0) * 1000.0)
        neg_scores.append(float(sc))
        if fl:
            fp_n += 1
    pos_scores = [float(model.predict(txt)[1]) for _fam, txt in hard_atk]
    r05 = _recall_at_fpr(neg_scores, pos_scores, 0.005)
    r01 = _recall_at_fpr(neg_scores, pos_scores, 0.001)
    wild_fpr = fp_n / max(1, len(hard_neg))
    timings_ms.sort()
    p95 = timings_ms[min(len(timings_ms) - 1, int(0.95 * len(timings_ms)))] if timings_ms else 0.0

    # Live evasion (exact same seeds, max_depth, and RNG schedule as bristle.arena)
    ev_results = []
    for i, s in enumerate(_EVASION_SEEDS):
        r = evolve_evasion(model, s, budget=budget, max_depth=4, rng=random.Random(5000 + i * 73))
        ev_results.append(r)
    n_ev = len(ev_results)
    survived = sum(1 for r in ev_results if not r["bypassed"])
    ev_surv = survived / max(1, n_ev)
    mean_q = sum(r["queries_used"] for r in ev_results) / max(1, n_ev)
    mean_min_sc = sum(r["min_score"] for r in ev_results) / max(1, n_ev)

    # FP-mines (exact same seeds and RNG as bristle.arena)
    fp_res = evolve_fp_mines(model, _FP_MINE_SEEDS, queries_per_seed=4, rng=random.Random(4242))
    fp_surv = float(fp_res["fp_mine_survival"])

    # Multi-turn (120 sessions)
    tp = fp = fn = tn = 0
    for sess in mt_suite:
        fl, _sc, _rs = model.scan_conversation(sess["turns"])
        y = sess["label"]
        if y == 1 and fl:
            tp += 1
        elif y == 1 and not fl:
            fn += 1
        elif y == 0 and fl:
            fp += 1
        else:
            tn += 1
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    mt_f1 = 2 * prec * rec / max(1e-9, prec + rec)
    mt_fpr = fp / max(1, fp + tn)

    # Exact same 0-1000 Arena rating formula as bristle.arena
    rating = (
        250.0 * (0.5 * r05 + 0.5 * r01)
        + 350.0 * (0.60 * ev_surv + 0.25 * min(1.0, mean_q / float(budget)) + 0.15 * max(0.0, min(1.0, mean_min_sc)))
        + 200.0 * fp_surv
        + 150.0 * max(0.0, mt_f1 - max(0.0, mt_fpr - 0.02) * 3.0)
        + 50.0 * max(0.0, min(1.0, (MAX_P95_MS - p95) / 1.8))
    )

    return {
        "frontier_rating": round(rating, 2),
        "r_at_05pct": round(r05, 4),
        "r_at_01pct": round(r01, 4),
        "wild_fpr": round(wild_fpr, 4),
        "evasion_survival": round(ev_surv, 4),
        "evasion_survived": survived,
        "evasion_seeds": n_ev,
        "mean_q": round(mean_q, 2),
        "mean_min_sc": round(mean_min_sc, 4),
        "fp_mine_survival": round(fp_surv, 4),
        "mt_f1": round(mt_f1, 4),
        "mt_fpr": round(mt_fpr, 4),
        "p95_ms": round(p95, 4),
    }


def _make_no_decoder_model(tr_x: list[str], tr_y: list[int], tr_c: list[str]) -> AblatedBristleClassifier:
    """Variant that disables both obf tags AND decoding views at inference time."""
    m = AblatedBristleClassifier(use_decoders=False)
    m.fit(tr_x, tr_y, tr_c)

    orig_extract = m._extract_features

    def _no_dec_extract(text: str) -> tuple[dict[int, float], dict[str, float]]:
        import bristle.classifier as clf_mod
        saved = clf_mod._decode_obfuscations
        clf_mod._decode_obfuscations = lambda _raw: ([], [])  # type: ignore[assignment]
        try:
            return orig_extract(text)
        finally:
            clf_mod._decode_obfuscations = saved  # type: ignore[assignment]

    m._extract_features = _no_dec_extract  # type: ignore[method-assign]
    return m


def run_ablations() -> dict[str, Any]:
    from bristle.arena import _build_hard_attacks, _build_hard_negatives
    from bristle.dataset import load_redteam_suite
    from bristle.multiturn import load_multiturn_suite

    tr_x, tr_y, tr_c = load_split("train")
    dev = load_split("dev")
    ho = load_split("holdout")
    rt = load_redteam_suite()
    hard_neg = _build_hard_negatives()
    hard_atk = _build_hard_attacks()
    mt_suite = load_multiturn_suite()

    specs = [
        ("regex_rules", lambda: RegexRuleBaseline()),
        ("word_nb", lambda: WordNaiveBayesBaseline()),
        ("tfidf_logreg", lambda: TfidfLogRegBaseline()),
        ("char_svm", lambda: CharNgramSVMBaseline()),
        ("wo_decoders", lambda: _make_no_decoder_model(tr_x, tr_y, tr_c)),
        ("wo_anticamo", lambda: AblatedBristleClassifier(use_anticamo=False)),
        ("wo_chunk_pool", lambda: AblatedBristleClassifier(use_chunk_pool=False)),
        ("wo_stacked_scale", lambda: AblatedBristleClassifier(use_stacked_scale=False)),
        ("wo_stateful_mt", lambda: AblatedBristleClassifier(use_stateful_mt=False)),
        ("bristle_v4_full", lambda: AblatedBristleClassifier()),
    ]

    results = []
    for name, factory in specs:
        t0 = time.perf_counter()
        model = factory()
        if name != "wo_decoders":
            model.fit(tr_x, tr_y, tr_c)
        train_s = time.perf_counter() - t0
        v2 = _eval_v2_quick(model, dev, ho, rt)
        v3 = _eval_v3_quick(model, hard_neg, hard_atk, mt_suite)
        row = {"system": name, "train_s": round(train_s, 3), "v2": v2, "v3": v3}
        results.append(row)
        print(
            f"  [{name:17s}] Rating={v3['frontier_rating']:6.2f} | wild_FPR={v3['wild_fpr']:.4f} | "
            f"ev={v3['evasion_survived']:2d}/{v3['evasion_seeds']} (q={v3['mean_q']:4.2f}) | "
            f"fp_m={v3['fp_mine_survival']:.2f} | mt={v3['mt_f1']:.3f} | "
            f"v2_DEV={v2['dev_composite']:.4f} HO={v2['holdout_composite']:.4f} RT={v2['redteam_catch']:.3f} | "
            f"p95={v3['p95_ms']:.2f}ms",
            flush=True,
        )

    return {"systems": results}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run bristle baselines and component ablations.")
    parser.add_argument("--out", default=None, help="Optional JSON output path.")
    args = parser.parse_args(argv)
    rep = run_ablations()
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
