"""Agregations de la consommation de tokens IA pour le dashboard admin.

Les trois besoins (total, par candidat, par modele) sont calcules par
MongoDB (`$match`/`$group`/`$sum`), jamais par une boucle Python sur des
enregistrements bruts. Voir tokens.md §6 pour le detail des pipelines et la
verification (mongomock 4.3.0) qui justifie de s'en ecarter de la reserve
documentee dans `admin_service.py` (celle-ci ne vaut que pour
`$dateToString`, que ces pipelines n'utilisent pas).
"""

from datetime import datetime, timedelta, timezone
from math import ceil
from typing import Dict, List, Tuple

from pymongo.database import Database
from app.core.config import settings

# Model identifiers declared by the supplied Cavi archive, not a promise of
# provider availability. Listing a reference never enables an API call.
CAVI_MODELS = ('gemini-3.6-flash', 'gemini-3.5-flash', 'gemini-3.7-flash', 'gemini-flash-latest')


def period_bounds(now: datetime = None) -> Tuple[datetime, datetime]:
    """Retourne `(debut_du_jour, debut_du_mois)`, en UTC.

    Meme convention que le reste du depot (`datetime.now(timezone.utc)`,
    voir tokens.md §6) : aucun melange UTC / heure locale.
    """
    now = now or datetime.now(timezone.utc)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start_of_month = start_of_day.replace(day=1)
    return start_of_day, start_of_month


_EMPTY_TOTALS = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "calls": 0}


def _totals(db: Database, since: datetime, extra_match: Dict = None) -> Dict[str, int]:
    match: Dict = {"created_at": {"$gte": since}}
    if extra_match:
        match.update(extra_match)
    pipeline = [
        {"$match": match},
        {
            "$group": {
                "_id": None,
                "input_tokens": {"$sum": "$input_tokens"},
                "output_tokens": {"$sum": "$output_tokens"},
                "total_tokens": {"$sum": "$total_tokens"},
                "calls": {"$sum": 1},
            }
        },
    ]
    rows = list(db.ai_usage.aggregate(pipeline))
    if not rows:
        return dict(_EMPTY_TOTALS)
    row = rows[0]
    return {
        "input_tokens": row["input_tokens"],
        "output_tokens": row["output_tokens"],
        "total_tokens": row["total_tokens"],
        "calls": row["calls"],
    }


def summary(db: Database, now: datetime = None) -> Dict[str, Dict[str, int]]:
    """Consommation totale, aujourd'hui et ce mois (tokens.md §6.1)."""
    start_of_day, start_of_month = period_bounds(now)
    return {
        "today": _totals(db, start_of_day),
        "month": _totals(db, start_of_month),
    }


def _totals_by_user(db: Database, since: datetime, user_ids: List[int] = None, until: datetime = None) -> Dict[int, int]:
    match: Dict = {"created_at": {"$gte": since}}
    if until is not None:
        match['created_at']['$lte'] = until
    if user_ids is not None:
        match["user_id"] = {"$in": user_ids}
    pipeline = [
        {"$match": match},
        {"$group": {"_id": "$user_id", "total_tokens": {"$sum": "$total_tokens"}}},
    ]
    return {row["_id"]: row["total_tokens"] for row in db.ai_usage.aggregate(pipeline)}


def by_candidate(db: Database, page: int, page_size: int, now: datetime = None) -> Tuple[List[Dict], int]:
    """Candidats actifs ce mois ou cette semaine, classes par total mensuel.

    La semaine commence le lundi a 00:00 UTC, y compris lorsqu'elle debute
    dans le mois precedent. Les totaux mensuels restent independants.
    """
    now = now or datetime.now(timezone.utc)
    start_of_day, start_of_month = period_bounds(now)
    start_of_week = start_of_day - timedelta(days=start_of_day.weekday())
    window = {"$gte": min(start_of_week, start_of_month), "$lte": now}

    count_pipeline = [
        {"$match": {"created_at": window}},
        {"$group": {"_id": "$user_id"}},
        {"$count": "total"},
    ]
    count_rows = list(db.ai_usage.aggregate(count_pipeline))
    total = count_rows[0]["total"] if count_rows else 0

    page_pipeline = [
        {"$match": {"created_at": window}},
        {"$group": {"_id": "$user_id", "total_tokens": {"$sum": {
            # BSON dates are UTC without a timezone attribute (also in mongomock).
            "$cond": [{"$gte": ["$created_at", start_of_month.replace(tzinfo=None)]}, "$total_tokens", 0]
        }}}},
        {"$sort": {"total_tokens": -1, "_id": 1}},
        {"$skip": (page - 1) * page_size},
        {"$limit": page_size},
    ]
    page_rows = list(db.ai_usage.aggregate(page_pipeline))
    page_user_ids = [row["_id"] for row in page_rows]

    today_by_user = _totals_by_user(db, start_of_day, page_user_ids, now) if page_user_ids else {}
    week_by_user = _totals_by_user(db, start_of_week, page_user_ids, now) if page_user_ids else {}
    identities = {
        doc["_id"]: doc
        for doc in db.users.find({"_id": {"$in": page_user_ids}}, {"full_name": 1, "email": 1})
    } if page_user_ids else {}

    items = []
    for row in page_rows:
        user_id = row["_id"]
        identity = identities.get(user_id, {})
        items.append(
            {
                "user_id": user_id,
                "full_name": identity.get("full_name", ""),
                "email": identity.get("email", ""),
                "today_tokens": today_by_user.get(user_id, 0),
                "week_tokens": week_by_user.get(user_id, 0),
                "month_tokens": row["total_tokens"],
            }
        )
    return items, total


def _by_model(db: Database, since: datetime) -> Dict[Tuple[str, str], int]:
    pipeline = [
        {"$match": {"created_at": {"$gte": since}}},
        {
            "$group": {
                "_id": {"provider": "$provider", "model": "$model"},
                "total_tokens": {"$sum": "$total_tokens"},
            }
        },
    ]
    return {(row["_id"]["provider"], row["_id"]["model"]): row["total_tokens"] for row in db.ai_usage.aggregate(pipeline)}


def by_model(db: Database, now: datetime = None) -> List[Dict]:
    """Consommation par (provider, modele), aujourd'hui et ce mois (tokens.md §6.3)."""
    start_of_day, start_of_month = period_bounds(now)
    today = _by_model(db, start_of_day)
    month = _by_model(db, start_of_month)

    configured = set()
    declared = set()
    for provider, model, enabled in [
        ('baseten', settings.BASETEN_MODEL, settings.baseten_is_configured),
        ('nvidia', settings.AI_MODEL, settings.ai_is_configured),
        ('gemini', settings.GEMINI_MODEL, settings.gemini_is_configured),
        ('openrouter', settings.OPENROUTER_MODEL, bool(settings.OPENROUTER_API_KEY.strip())),
    ]:
        if model.strip():
            declared.add((provider, model))
            if enabled:
                configured.add((provider, model))
    cavi = {('gemini', model) for model in CAVI_MODELS}
    keys = set(today.keys()) | set(month.keys()) | declared | cavi
    items = [
        {
            "provider": provider,
            "model": model,
            "today_tokens": today.get((provider, model), 0),
            "month_tokens": month.get((provider, model), 0),
            "is_cavi_model": (provider, model) in cavi,
            "is_configured": (provider, model) in configured,
        }
        for provider, model in keys
    ]
    items.sort(key=lambda item: (-item["month_tokens"], item["provider"], item["model"]))
    return items


def total_pages(total: int, page_size: int) -> int:
    return max(1, ceil(total / page_size)) if total else 1
