"""Logique metier de l'espace administrateur : seed, listing, profil.

Reutilise `auth_service` pour tout ce qui touche aux comptes (recherche par
email, hachage) plutot que de dupliquer cette logique.
"""

import re
from datetime import date, datetime, timedelta, timezone
from math import ceil
from typing import Dict, List, Optional, Tuple

from pymongo.database import Database

from app.core.security import hash_password, verify_password
from app.models_mongo.counters import next_id
from app.models_mongo.user import ADMIN_ROLE, User
from app.schemas.admin import AdminProfileUpdate
from app.services import auth_service


class AdminError(Exception):
    """Erreur metier liee a l'espace administrateur."""


class IncorrectCurrentPasswordError(AdminError):
    """Le mot de passe actuel fourni ne correspond pas au compte."""


def ensure_admin_user(db: Database, email: str, password: str, full_name: str = "Administrateur") -> Tuple[User, bool]:
    """Cree le premier administrateur si besoin, sinon garantit son role.

    Idempotent : rejouable sans effet de bord.
    - Compte absent -> cree avec le role ADMIN.
    - Compte present, role != ADMIN -> promu ADMIN (mot de passe INCHANGE :
      relancer le seed ne doit jamais ecraser un mot de passe deja modifie).
    - Compte present et deja ADMIN -> aucune ecriture.

    Retourne `(user, created)`.
    """
    normalized_email = email.strip().lower()
    existing = auth_service.get_user_by_email(db, normalized_email)

    if existing is None:
        now = datetime.now(timezone.utc)
        document = {
            "_id": next_id(db, "users"),
            "full_name": full_name,
            "email": normalized_email,
            "password_hash": hash_password(password),
            "role": ADMIN_ROLE,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        db.users.insert_one(document)
        return User.from_document(document), True

    if existing.role != ADMIN_ROLE:
        db.users.update_one(
            {"_id": existing.id},
            {"$set": {"role": ADMIN_ROLE, "updated_at": datetime.now(timezone.utc)}},
        )
        existing = auth_service.get_user_by_id(db, existing.id)
        assert existing is not None

    return existing, False


def list_users(db: Database, page: int, page_size: int, search: Optional[str] = None) -> Tuple[list, int]:
    """Page d'utilisateurs, triee par date de creation decroissante.

    La pagination et le filtrage sont executes par MongoDB (`skip`/`limit`,
    `count_documents`) : aucune liste complete n'est chargee en memoire.
    """
    query: dict = {}
    if search:
        # re.escape : une recherche utilisateur ne doit jamais etre interpretee
        # comme un motif regex (cout, ou resultats surprenants avec `.`/`*`).
        pattern = re.escape(search.strip())
        query["$or"] = [
            {"full_name": {"$regex": pattern, "$options": "i"}},
            {"email": {"$regex": pattern, "$options": "i"}},
        ]

    total = db.users.count_documents(query)
    cursor = (
        db.users.find(query)
        .sort("created_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    users = [User.from_document(document) for document in cursor]
    return users, total


def total_pages(total: int, page_size: int) -> int:
    return max(1, ceil(total / page_size))


def dashboard_stats(db: Database) -> Tuple[int, int]:
    """Retourne `(total_users, total_admins)`."""
    return db.users.count_documents({}), db.users.count_documents({"role": ADMIN_ROLE})


def _to_naive_utc(value: datetime) -> datetime:
    """Neutralise le fuseau plutot que de supposer coherent naive/aware.

    PyMongo renvoie des `datetime` naifs (UTC implicite) contre une vraie
    instance MongoDB, mais `mongomock` (utilise en test) peut conserver le
    `tzinfo` tel qu'insere par `auth_service`/`ensure_admin_user`
    (`datetime.now(timezone.utc)`). Comparer les deux formes leverait
    `TypeError: can't compare offset-naive and offset-aware datetimes` : on
    normalise donc systematiquement avant toute comparaison/regroupement.
    """
    return value.replace(tzinfo=None) if value.tzinfo is not None else value


def registrations_by_day(db: Database, days: int) -> List[Dict[str, object]]:
    """Nombre d'inscriptions par jour sur les `days` derniers jours (aujourd'hui inclus).

    Regroupe cote Python plutot que via un pipeline d'agregation Mongo
    (`$group`/`$dateToString`) : ce dernier n'est que partiellement supporte
    par `mongomock` (utilise en test), et le volume de la collection `users`
    reste tres largement compatible avec un comptage en memoire sur une seule
    colonne projetee. Les jours sans inscription apparaissent avec `count=0`
    (pas de trou dans la courbe).
    """
    days = max(1, min(days, 365))
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=days - 1)

    counts: Dict[date, int] = {start_date + timedelta(days=offset): 0 for offset in range(days)}
    for document in db.users.find({}, {"created_at": 1}):
        day = _to_naive_utc(document["created_at"]).date()
        if day in counts:
            counts[day] += 1

    return [{"date": day.isoformat(), "count": counts[day]} for day in sorted(counts)]


def update_admin_profile(db: Database, admin: User, payload: AdminProfileUpdate) -> User:
    """Applique les modifications de profil de l'administrateur connecte.

    Leve `auth_service.EmailAlreadyRegisteredError` si le nouvel email est
    deja utilise par un autre compte, `IncorrectCurrentPasswordError` si le
    changement de mot de passe est demande avec un mot de passe actuel
    invalide.
    """
    updates: dict = {}

    if payload.full_name is not None:
        updates["full_name"] = payload.full_name

    if payload.email is not None and payload.email != admin.email:
        existing = auth_service.get_user_by_email(db, payload.email)
        if existing is not None and existing.id != admin.id:
            raise auth_service.EmailAlreadyRegisteredError(payload.email)
        updates["email"] = payload.email

    if payload.new_password is not None:
        if not verify_password(payload.current_password or "", admin.password_hash):
            raise IncorrectCurrentPasswordError()
        updates["password_hash"] = hash_password(payload.new_password)

    if not updates:
        return admin

    updates["updated_at"] = datetime.now(timezone.utc)
    db.users.update_one({"_id": admin.id}, {"$set": updates})

    refreshed = auth_service.get_user_by_id(db, admin.id)
    assert refreshed is not None
    return refreshed
