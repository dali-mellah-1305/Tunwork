"""Attribution et enregistrement de la consommation de tokens IA.

`app/services/ai/service.py` est le seul endroit du depot qui emette un appel
fournisseur (`_complete_with_model`), mais il n'a acces ni a la requete HTTP
ni a la base : il ne sait donc pas qui a declenche l'appel. Plutot que
d'ajouter `user_id` aux signatures des 6 fonctions publiques du service IA
(diff large sur un composant partage, tests existants impactes pour une
donnee qui n'a aucun role dans la generation elle-meme), l'identite du
candidat est portee par une `ContextVar` que chaque route pose autour de son
appel IA via `track()`. Voir tokens.md §4.

Piege a respecter : `track()` doit etre appele dans le CORPS de la route, pas
dans une dependance FastAPI. Les dependances synchrones (`get_current_user`,
`get_db`) tournent chacune dans leur propre worker de threadpool avec une
COPIE du contexte : une ContextVar posee la ne remonterait jamais jusqu'au
corps de la route.

Le monitoring ne doit jamais casser une generation de CV : `record()` est
entierement silencieux en cas d'absence de contexte, d'usage inexploitable ou
d'echec d'ecriture Mongo.
"""

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, NamedTuple, Optional

from pymongo.database import Database

logger = logging.getLogger("tunwork.ai")


@dataclass
class _Attribution:
    db: Database
    user_id: int
    feature: str
    cv_id: Optional[int] = None


_context: ContextVar[Optional[_Attribution]] = ContextVar("ai_usage_context", default=None)


@contextmanager
def track(db: Database, user_id: int, feature: str, cv_id: Optional[int] = None) -> Iterator[None]:
    """A poser autour d'un appel au service IA, dans le corps de la route."""
    token = _context.set(_Attribution(db=db, user_id=user_id, feature=feature, cv_id=cv_id))
    try:
        yield
    finally:
        _context.reset(token)


class NormalizedUsage(NamedTuple):
    input_tokens: int
    output_tokens: int
    total_tokens: int


def normalize_usage(usage: Any) -> Optional[NormalizedUsage]:
    """Normalise l'objet `usage` OpenAI-compatible renvoye par les 4 paliers.

    Reimplementation volontairement autonome (et non un import de
    `service.py::_usage_values`) : `service.py` appelle `record()` plus bas
    dans ce module, un import dans l'autre sens creerait un cycle. Meme forme
    de donnees (`prompt_tokens`/`completion_tokens`/`total_tokens`), objet ou
    dict.

    Retourne `None` si le fournisseur n'a rien renvoye d'exploitable : aucun
    enregistrement n'est alors fabrique (voir tokens.md §3/§4).
    """
    if usage is None:
        prompt = completion = total = None
    elif isinstance(usage, dict):
        prompt = usage.get("prompt_tokens")
        completion = usage.get("completion_tokens")
        total = usage.get("total_tokens")
    else:
        prompt = getattr(usage, "prompt_tokens", None)
        completion = getattr(usage, "completion_tokens", None)
        total = getattr(usage, "total_tokens", None)

    if prompt is None and completion is None and total is None:
        return None

    input_tokens = int(prompt or 0)
    output_tokens = int(completion or 0)
    # `total_tokens` fait autorite quand le fournisseur le fournit ; sinon
    # seulement, on le reconstitue. Les deux ne sont jamais additionnes, et
    # les sous-categories (cached_tokens, reasoning_tokens) - des
    # sous-ensembles de prompt/completion - ne sont jamais ajoutees au total.
    total_tokens = int(total) if total is not None else input_tokens + output_tokens
    return NormalizedUsage(input_tokens, output_tokens, total_tokens)


def _serialize_raw_usage(usage: Any) -> Optional[Dict[str, Any]]:
    """Best-effort : ne doit jamais faire echouer l'enregistrement."""
    if usage is None:
        return None
    try:
        if isinstance(usage, dict):
            return usage
        model_dump = getattr(usage, "model_dump", None)
        if callable(model_dump):
            return model_dump()
        return dict(usage)
    except Exception:
        return None


def record(*, provider: str, model: str, usage: Any, outcome: str, latency_ms: int) -> None:
    """Enregistre un appel fournisseur reellement execute et porteur d'un usage.

    Ne leve jamais : appele depuis `_complete_with_model`, une panne ici ne
    doit jamais faire echouer la generation de CV en cours.
    """
    context = _context.get()
    if context is None:
        return  # hors requete instrumentee (test interne, script) : rien a rattacher

    normalized = normalize_usage(usage)
    if normalized is None:
        return  # le fournisseur n'a rien renvoye d'exploitable : on n'invente rien

    document = {
        "user_id": context.user_id,
        "cv_id": context.cv_id,
        "feature": context.feature,
        "provider": provider,
        "model": model,
        "input_tokens": normalized.input_tokens,
        "output_tokens": normalized.output_tokens,
        "total_tokens": normalized.total_tokens,
        "outcome": outcome,
        "latency_ms": latency_ms,
        "raw_usage": _serialize_raw_usage(usage),
        "created_at": datetime.now(timezone.utc),
    }
    try:
        context.db.ai_usage.insert_one(document)
    except Exception:
        # Une panne d'ecriture du monitoring ne doit jamais faire echouer une
        # generation de CV : on perd une mesure, pas une fonctionnalite.
        logger.warning(
            "ai_usage record_failed provider=%s model=%s feature=%s",
            provider,
            model,
            context.feature,
        )
