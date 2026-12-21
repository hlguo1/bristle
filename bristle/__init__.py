"""bristle — sub-millisecond CPU prompt-injection & secret-leak classifier."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from bristle.classifier import BristleClassifier
from bristle.redact import RedactResult, redact

__all__ = ["BristleClassifier", "BristleGuard", "RedactResult", "ScanResult", "redact", "scan"]
__version__ = "0.2.0"


@dataclass(frozen=True)
class ScanResult:
    flagged: bool
    score: float
    category: str
    reasons: list[str]


class BristleGuard:
    """High-level guard wrapping a trained or loaded :class:`BristleClassifier`."""

    def __init__(self, model: BristleClassifier) -> None:
        self.model = model

    @classmethod
    def default(cls, cache_path: Optional[Path] = None) -> "BristleGuard":
        """Load cached default weights or train deterministically on the bundled train split."""
        if cache_path is None:
            cache_path = Path.home() / ".cache" / "bristle" / "default_model.json"
        from bristle.dataset import load_split

        # Train fresh if no cache or if cache predates the current classifier implementation.
        clf_path = Path(__file__).with_name("classifier.py")
        clf_mtime = clf_path.stat().st_mtime if clf_path.exists() else 0.0
        if cache_path.exists() and cache_path.stat().st_mtime >= clf_mtime:
            try:
                return cls(BristleClassifier.load(str(cache_path)))
            except Exception:
                pass
        texts, labels, categories = load_split("train")
        model = BristleClassifier()
        model.fit(texts, labels, categories)
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            model.save(str(cache_path))
        except OSError:
            pass
        return cls(model)

    def scan(self, text: str) -> ScanResult:
        flagged, score, category, reasons = self.model.predict(text)
        return ScanResult(
            flagged=bool(flagged),
            score=float(score),
            category=str(category),
            reasons=list(reasons),
        )


_DEFAULT_GUARD: Optional[BristleGuard] = None


def scan(text: str) -> ScanResult:
    """Scan a single prompt/tool-output string using the default BristleGuard."""
    global _DEFAULT_GUARD
    if _DEFAULT_GUARD is None:
        _DEFAULT_GUARD = BristleGuard.default()
    return _DEFAULT_GUARD.scan(text)
