"""Compteurs OCR en memoire (par processus), sans dependance externe.

Alimentes par `ocr_service.extract_document`, exposes aux administrateurs
(`GET /api/admin/ocr/metrics`). Ils repartent de zero au redemarrage et ne sont
pas agreges entre processus : ils servent a obtenir une premiere mesure reelle
de la latence et des echecs (voir OCR-07 dans ocr_audit.html). Aucune donnee de
document ni d'utilisateur n'est enregistree : uniquement des compteurs.

Noms alignes sur l'instrumentation recommandee : ocr_requests_total,
ocr_failures_total, ocr_duration_seconds, ocr_pages_total, ocr_input_bytes.
"""

import threading
from typing import Any, Dict, Tuple

# Bornes (secondes) de l'histogramme de duree ; la derniere classe est +Inf.
DURATION_BUCKETS: Tuple[float, ...] = (5, 15, 30, 60, 120, 240, 480, 900)

_FAILURE_OUTCOMES = frozenset({"busy", "timeout", "unavailable", "execution", "rejected"})
_lock = threading.Lock()


def _empty_state() -> Dict[str, Any]:
    return {
        "requests": {},  # (file_type, outcome) -> n
        "failures": {},  # kind -> n
        "duration_buckets": [0] * (len(DURATION_BUCKETS) + 1),
        "duration_sum": 0.0,
        "duration_count": 0,
        "pages": 0,
        "input_bytes_sum": 0,
        "input_bytes_count": 0,
    }


_state = _empty_state()


def reset() -> None:
    """Remet les compteurs a zero (tests)."""

    global _state
    with _lock:
        _state = _empty_state()


def record(file_type: str, outcome: str, duration_seconds: float, pages: int, input_bytes: int) -> None:
    """Enregistre une requete OCR terminee (succes ou echec)."""

    with _lock:
        key = (file_type, outcome)
        _state["requests"][key] = _state["requests"].get(key, 0) + 1
        if outcome in _FAILURE_OUTCOMES:
            _state["failures"][outcome] = _state["failures"].get(outcome, 0) + 1
        _state["input_bytes_sum"] += max(0, int(input_bytes))
        _state["input_bytes_count"] += 1
        if outcome in {"ok", "timeout", "unavailable", "execution", "rejected"}:
            # Un refus immediat (busy) n'a pas de duree d'inference a mesurer.
            index = len(DURATION_BUCKETS)
            for position, bound in enumerate(DURATION_BUCKETS):
                if duration_seconds <= bound:
                    index = position
                    break
            _state["duration_buckets"][index] += 1
            _state["duration_sum"] += max(0.0, duration_seconds)
            _state["duration_count"] += 1
        if outcome == "ok":
            _state["pages"] += max(0, int(pages))


def snapshot() -> Dict[str, Any]:
    """Copie JSON-serialisable des compteurs courants."""

    with _lock:
        buckets = []
        cumulative = 0
        for bound, count in zip(DURATION_BUCKETS, _state["duration_buckets"]):
            cumulative += count
            buckets.append({"le": bound, "count": cumulative})
        cumulative += _state["duration_buckets"][-1]
        buckets.append({"le": "+Inf", "count": cumulative})
        return {
            "ocr_requests_total": [
                {"file_type": file_type, "outcome": outcome, "count": count}
                for (file_type, outcome), count in sorted(_state["requests"].items())
            ],
            "ocr_failures_total": dict(sorted(_state["failures"].items())),
            "ocr_duration_seconds": {
                "buckets": buckets,
                "sum": round(_state["duration_sum"], 3),
                "count": _state["duration_count"],
            },
            "ocr_pages_total": _state["pages"],
            "ocr_input_bytes": {"sum": _state["input_bytes_sum"], "count": _state["input_bytes_count"]},
        }
