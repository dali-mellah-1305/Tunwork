"""Quota de generations IA : 3 essais / 24h glissantes, par profil ET par appareil.

Voir 3_Essaies.md (section E) pour l'analyse complete. Resume du mecanisme :

Chaque essai autorise cree un document dans `ai_generation_attempts` portant
a la fois `user_id` (le "profil") et `device_hash` (l'"appareil", voir
`app/api/device.py` - PAS une adresse MAC). `reserve_attempt()` insere
D'ABORD ce document, puis calcule son RANG dans chacune des deux fenetres
glissantes de 24h ((created_at, _id) est un ordre total strict sur les
documents inseres). Si l'un des deux rangs depasse le quota, le document est
retire et la reservation est refusee.

Ce motif "inserer puis verifier son rang" evite la faille classique du
"compter puis inserer" (deux lecteurs voient 2, les deux inserent, on
atteint 4) sans transaction multi-documents - MongoDB tourne ici en
standalone (voir 3_Essaies.md section A), les transactions ne sont pas
disponibles. Il ne repose que sur une garantie fournie aussi bien par
MongoDB reel que par mongomock : une requete voit sa propre ecriture.

Ce module ne connait rien du fournisseur IA : `reserve_attempt()` doit
imperativement etre appele AVANT tout appel a `app.services.ai.service`, et
`finalize_attempt()`/`release_attempt()` juste apres (voir 3_Essaies.md
section G, "Quand l'essai est consomme").
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import settings

COLLECTION = "ai_generation_attempts"


def _max_quota() -> int:
    return settings.AI_GENERATION_QUOTA_MAX


def _window() -> timedelta:
    return timedelta(hours=settings.AI_GENERATION_QUOTA_WINDOW_HOURS)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class QuotaState:
    """Etat du quota apres une operation : ce que le frontend a le droit de savoir.

    `remaining` est deja le minimum entre profil et appareil (voir
    3_Essaies.md section 13) ; `next_available_at` est l'instant reel a
    partir duquel une generation redeviendra possible, ou None si le quota
    n'est pas actuellement bloquant.
    """

    limit: int
    remaining: int
    next_available_at: Optional[datetime]


class QuotaExceededError(Exception):
    """Le quota profil et/ou appareil est deja epuise. `state` porte le detail a afficher."""

    def __init__(self, state: QuotaState):
        super().__init__("Quota de generation IA atteint.")
        self.state = state


def _window_attempts(db: Database, key_filter: Dict[str, Any], now: datetime) -> List[Dict[str, Any]]:
    """Essais de la fenetre glissante pour une cle (profil ou appareil), du plus ancien au plus recent.

    (created_at, _id) est un ordre total strict : deux documents ne peuvent
    jamais etre ex-aequo (les ObjectId sont uniques), ce qui rend le rang
    calcule ci-dessous deterministe meme entre deux essais crees a la
    microseconde pres.
    """
    cutoff = now - _window()
    cursor = db[COLLECTION].find(
        {**key_filter, "created_at": {"$gt": cutoff}}, {"_id": 1, "created_at": 1}
    ).sort([("created_at", 1), ("_id", 1)])
    return list(cursor)


def _rank_of(attempts: List[Dict[str, Any]], attempt_id: Any) -> int:
    """Position 1-based de `attempt_id` dans `attempts`. 0 s'il n'y figure plus (hors fenetre)."""
    for index, doc in enumerate(attempts):
        if doc["_id"] == attempt_id:
            return index + 1
    return 0


def _next_available_at(attempts: List[Dict[str, Any]]) -> Optional[datetime]:
    """Instant ou la fenetre glissante repassera sous le quota (3_Essaies.md section F).

    Avec un quota de 3 et des essais [t1, t2, t3] (du plus ancien au plus
    recent), le prochain essai redevient possible quand t1 sort de la
    fenetre, soit a t1 + WINDOW - a cet instant il ne reste plus que 2 essais
    dans la fenetre.
    """
    max_quota = _max_quota()
    if len(attempts) < max_quota:
        return None
    return attempts[-max_quota]["created_at"] + _window()


def _max_or_none(a: Optional[datetime], b: Optional[datetime]) -> Optional[datetime]:
    if a is None:
        return b
    if b is None:
        return a
    return max(a, b)


def peek_quota(db: Database, user_id: int, device_hash: str, endpoint: Optional[str] = None) -> QuotaState:
    """Consulte le quota sans le consommer (reponse 429, affichage eventuel).

    `remaining` est le minimum entre les deux quotas (§13) ; si l'un des deux
    est deja epuise, `next_available_at` reflete celui qui bloque reellement
    (le plus tardif des deux, §13 : "le prochain instant qui permettra
    reellement une nouvelle generation").
    """
    now = _utcnow()
    max_quota = _max_quota()
    scope = {"endpoint": endpoint} if endpoint else {}
    profile_attempts = _window_attempts(db, {"user_id": user_id, **scope}, now)
    device_attempts = _window_attempts(db, {"device_hash": device_hash, **scope}, now)
    return QuotaState(
        limit=max_quota,
        remaining=max(0, min(max_quota - len(profile_attempts), max_quota - len(device_attempts))),
        next_available_at=_max_or_none(
            _next_available_at(profile_attempts), _next_available_at(device_attempts)
        ),
    )


def reserve_attempt(
    db: Database, user_id: int, device_hash: str, generation_id: str, endpoint: str
) -> QuotaState:
    """Reserve un essai de generation, ou leve `QuotaExceededError`.

    Aucun appel au fournisseur IA ne doit avoir eu lieu avant cet appel : le
    but explicite est de refuser une generation AVANT toute consommation de
    tokens (3_Essaies.md section G).

    Idempotent sur `generation_id` : deux requetes portant le meme
    `generation_id` (ex. un clic qui declenche `improve/content` ET
    `improve/form` en parallele, voir QuickImprovePanel) partagent le meme
    document et obtiennent donc la meme decision - un seul essai consomme
    pour une seule action utilisateur.
    """
    now = _utcnow()
    # The full CV generator has its own three attempts. Other actions must
    # not spend these attempts; provider retries stay inside one reservation.
    quota_endpoint = 'generate' if endpoint == 'generate' else None
    scope = {"endpoint": quota_endpoint} if quota_endpoint else {}
    doc = {
        "user_id": user_id,
        "device_hash": device_hash,
        "generation_id": generation_id,
        "endpoint": endpoint,
        "created_at": now,
        "status": "reserved",
    }

    try:
        attempt_id = db[COLLECTION].insert_one(doc).inserted_id
    except DuplicateKeyError:
        existing = db[COLLECTION].find_one({"generation_id": generation_id})
        if existing is None:
            # Course perdue : un autre thread a deja rejete et supprime ce
            # generation_id entre notre echec d'insertion et cette relecture.
            raise QuotaExceededError(peek_quota(db, user_id, device_hash, quota_endpoint))
        attempt_id = existing["_id"]
        now = existing["created_at"]

    profile_attempts = _window_attempts(db, {"user_id": user_id, **scope}, now)
    device_attempts = _window_attempts(db, {"device_hash": device_hash, **scope}, now)
    profile_rank = _rank_of(profile_attempts, attempt_id)
    device_rank = _rank_of(device_attempts, attempt_id)

    max_quota = _max_quota()
    if profile_rank == 0 or profile_rank > max_quota or device_rank > max_quota:
        # delete_one est idempotent (voir validation mongomock, etape 1) :
        # aucun risque a le rappeler si une autre requete a deja nettoye ce
        # document (cas concurrent, cf. la branche DuplicateKeyError ci-dessus).
        db[COLLECTION].delete_one({"_id": attempt_id})
        raise QuotaExceededError(peek_quota(db, user_id, device_hash, quota_endpoint))

    return QuotaState(
        limit=max_quota,
        remaining=min(max_quota - profile_rank, max_quota - device_rank),
        next_available_at=_max_or_none(
            _next_available_at(profile_attempts), _next_available_at(device_attempts)
        ),
    )


def finalize_attempt(db: Database, generation_id: str, status: str) -> None:
    """Marque l'issue d'un essai reserve. Ne LIBERE jamais l'essai.

    A appeler uniquement apres que le fournisseur IA a effectivement ete
    contacte (succes ou echec) : a partir de ce moment des tokens ont pu etre
    factures, l'essai reste du consomme quoi qu'il arrive ensuite (pas de
    contournement du quota par des erreurs repetees, 3_Essaies.md section 7).
    """
    db[COLLECTION].update_one({"generation_id": generation_id}, {"$set": {"status": status}})


def release_attempt(db: Database, generation_id: str) -> None:
    """Rend un essai reserve. Reserve aux cas ou AUCUN appel fournisseur n'a ete emis."""
    db[COLLECTION].delete_one({"generation_id": generation_id})
