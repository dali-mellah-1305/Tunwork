"""Chronometrage par etape et budget global d'un import de CV.

Un import traverse plusieurs services (routeur de format, rendu PDF,
pretraitement et OCR dans le runtime, normalisation, LLM, MongoDB). Chacun
ajoute sa duree au suivi courant, porte par une `ContextVar` (donc propre au
thread du job), et un resume unique est journalise en fin d'import. Seules des
durees sont enregistrees, jamais de contenu du CV.

Le meme objet porte l'echeance globale (CV_IMPORT_TIMEOUT_SECONDS) : l'OCR et le
LLM bornent leurs propres delais par `remaining_seconds()` pour que l'ensemble
du pipeline tienne dans le budget.
"""

from __future__ import annotations

import contextlib
import contextvars
import logging
import time
from typing import Dict, Iterator, Optional

logger = logging.getLogger("tunwork.cv_import")

# Ordre d'affichage du resume ; une etape absente (ex. OCR pour un DOCX) vaut 0.
STAGES = ("router", "native_text", "pdf_render", "preprocess", "ocr", "photo", "normalize", "llm", "mongo")


class ImportTimings:
    def __init__(self, budget_seconds: Optional[float] = None):
        # perf_counter pour les durees : time.monotonic n'a qu'une resolution de
        # ~15 ms sous Windows (etapes rapides mesurees a 0 ms).
        self.started = time.perf_counter()
        self.deadline = self.started + budget_seconds if budget_seconds else None
        self.stages: Dict[str, int] = {}

    def add(self, stage: str, milliseconds: float) -> None:
        self.stages[stage] = self.stages.get(stage, 0) + max(0, int(milliseconds))

    def remaining_seconds(self) -> Optional[float]:
        if self.deadline is None:
            return None
        return self.deadline - time.perf_counter()

    def total_ms(self) -> int:
        return int((time.perf_counter() - self.started) * 1000)

    def summary(self) -> Dict[str, int]:
        result = {f"{stage}_ms": self.stages.get(stage, 0) for stage in STAGES}
        result["total_ms"] = self.total_ms()
        return result


_current: contextvars.ContextVar[Optional[ImportTimings]] = contextvars.ContextVar(
    "cv_import_timings", default=None
)


@contextlib.contextmanager
def track(budget_seconds: Optional[float] = None) -> Iterator[ImportTimings]:
    """Ouvre le suivi d'un import (a poser dans le thread qui execute le pipeline)."""

    timings = ImportTimings(budget_seconds)
    token = _current.set(timings)
    try:
        yield timings
    finally:
        _current.reset(token)


@contextlib.contextmanager
def stage(name: str) -> Iterator[None]:
    """Ajoute la duree du bloc a l'etape `name` (sans effet hors d'un import suivi)."""

    started = time.perf_counter()
    try:
        yield
    finally:
        record(name, (time.perf_counter() - started) * 1000)


def record(name: str, milliseconds: float) -> None:
    timings = _current.get()
    if timings is not None:
        timings.add(name, milliseconds)


def remaining_seconds() -> Optional[float]:
    """Temps restant avant l'echeance globale, ou None hors d'un import borne."""

    timings = _current.get()
    return timings.remaining_seconds() if timings is not None else None


def log_summary(outcome: str, rid: str, doc_type: str = "-") -> None:
    timings = _current.get()
    if timings is None:
        return
    parts = " ".join(f"{key}={value}" for key, value in timings.summary().items())
    logger.info("cv_import timings outcome=%s type=%s %s rid=%s", outcome, doc_type, parts, rid)
