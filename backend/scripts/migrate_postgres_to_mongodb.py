"""Migration ponctuelle des donnees PostgreSQL (schema pre-migration) vers MongoDB.

Conserve apres la migration (voir README) au cas ou elle doive etre
reproduite - par exemple contre une sauvegarde PostgreSQL archivee.

Idempotent : chaque utilisateur/CV PostgreSQL est upserte dans Mongo sur son
identifiant d'origine, reutilise tel quel comme `_id` (voir la strategie
d'ID documentee dans `app/models_mongo/counters.py` : `users`/`cvs` restent
des entiers pour ne pas casser le JWT, les routes `cv_id: int` et les types
frontend `id: number`). Relancer ce script ne cree donc jamais de doublon
pour `users`/`cvs`. `cv_versions` n'a pas d'identifiant stable a reutiliser
(son `_id` Mongo est un `ObjectId` natif, cf. `app/models_mongo/cv_version.py`) :
l'idempotence y est assuree par upsert sur `(cv_id, created_at, label)`.

A la fin, la sequence `counters` (users/cvs) est avancee au moins jusqu'au
plus grand id migre, pour qu'un nouvel utilisateur/CV cree ensuite via
l'application n'entre jamais en collision avec un id migre.

Necessite `psycopg[binary]` (voir scripts/requirements-migrate.txt), qui
n'est plus une dependance du reste du backend.

Usage :
    cd backend
    venv/Scripts/pip.exe install -r scripts/requirements-migrate.txt
    venv/Scripts/python.exe -m scripts.migrate_postgres_to_mongodb \\
        --postgres-dsn postgresql://tunwork:tunwork_password@localhost:5432/tunwork

A defaut de --postgres-dsn, les variables d'environnement standard libpq
(PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE) sont utilisees. La cible
MongoDB est celle configuree par MONGODB_URI/MONGODB_DB_NAME (voir .env).
"""

import argparse
import logging
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psycopg  # noqa: E402
from psycopg import sql  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402
from pymongo.database import Database  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.database import mongo  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s | %(message)s")
logger = logging.getLogger("migrate_postgres_to_mongodb")

_CHILD_TABLE_FOR_FIELD = {
    "experiences": "cv_experiences",
    "education_entries": "cv_education_entries",
    "skills": "cv_skills",
    "languages": "cv_languages",
    "certifications": "cv_certifications",
    "projects": "cv_projects",
}
_ITEM_EXCLUDE = {"id", "cv_id", "created_at", "updated_at"}
_ENTRY_EXCLUDE = {"id", "custom_section_id", "created_at", "updated_at"}


def _jsonify(value: Any) -> Any:
    """Convertit recursivement les `date`/`datetime` en ISO - BSON n'a pas de type `date`."""
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, list):
        return [_jsonify(item) for item in value]
    if isinstance(value, dict):
        return {key: _jsonify(item) for key, item in value.items()}
    return value


def _fetch_section_items(cur, table: str, cv_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        sql.SQL("SELECT * FROM {} WHERE cv_id = %s ORDER BY order_index").format(sql.Identifier(table)),
        (cv_id,),
    )
    return [
        {key: _jsonify(value) for key, value in row.items() if key not in _ITEM_EXCLUDE} for row in cur.fetchall()
    ]


def _fetch_custom_sections(cur, cv_id: int) -> List[Dict[str, Any]]:
    cur.execute(
        "SELECT * FROM cv_custom_sections WHERE cv_id = %s ORDER BY order_index",
        (cv_id,),
    )
    sections = cur.fetchall()

    result: List[Dict[str, Any]] = []
    for section in sections:
        cur.execute(
            "SELECT * FROM cv_custom_section_entries WHERE custom_section_id = %s ORDER BY order_index",
            (section["id"],),
        )
        entries = cur.fetchall()
        result.append(
            {
                "order_index": section["order_index"],
                "kind": section["kind"],
                "title": section["title"],
                "is_visible": section["is_visible"],
                "entries": [
                    {key: _jsonify(value) for key, value in entry.items() if key not in _ENTRY_EXCLUDE}
                    for entry in entries
                ],
            }
        )
    return result


def migrate_users(pg_cur, mongo_db: Database) -> int:
    pg_cur.execute("SELECT * FROM users ORDER BY id")
    rows = pg_cur.fetchall()

    migrated = 0
    max_id = 0
    for row in rows:
        try:
            document = {
                "_id": row["id"],
                "full_name": row["full_name"],
                "email": row["email"],
                "password_hash": row["password_hash"],
                "is_active": row["is_active"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            mongo_db.users.replace_one({"_id": document["_id"]}, document, upsert=True)
            max_id = max(max_id, row["id"])
            migrated += 1
        except Exception:
            logger.exception("Echec de migration pour users.id=%s", row.get("id"))

    if max_id:
        mongo_db.counters.update_one({"_id": "users"}, {"$max": {"seq": max_id}}, upsert=True)
    return migrated


def migrate_cvs(pg_cur, mongo_db: Database) -> int:
    pg_cur.execute("SELECT * FROM cvs ORDER BY id")
    rows = pg_cur.fetchall()

    migrated = 0
    max_id = 0
    for cv_row in rows:
        cv_id = cv_row["id"]
        try:
            document = {key: _jsonify(value) for key, value in cv_row.items() if key != "id"}
            document["_id"] = cv_id
            for field_name, table in _CHILD_TABLE_FOR_FIELD.items():
                document[field_name] = _fetch_section_items(pg_cur, table, cv_id)
            document["custom_sections"] = _fetch_custom_sections(pg_cur, cv_id)

            mongo_db.cvs.replace_one({"_id": cv_id}, document, upsert=True)
            max_id = max(max_id, cv_id)
            migrated += 1
        except Exception:
            logger.exception("Echec de migration pour cvs.id=%s", cv_id)

    if max_id:
        mongo_db.counters.update_one({"_id": "cvs"}, {"$max": {"seq": max_id}}, upsert=True)
    return migrated


def migrate_cv_versions(pg_cur, mongo_db: Database) -> int:
    pg_cur.execute("SELECT * FROM cv_versions ORDER BY id")
    rows = pg_cur.fetchall()

    migrated = 0
    for row in rows:
        try:
            key = {"cv_id": row["cv_id"], "created_at": row["created_at"], "label": row["label"]}
            document = {
                **key,
                "snapshot": _jsonify(row["snapshot"]),
                "legacy_id": row["id"],
            }
            mongo_db.cv_versions.update_one(key, {"$setOnInsert": document}, upsert=True)
            migrated += 1
        except Exception:
            logger.exception("Echec de migration pour cv_versions.id=%s", row.get("id"))

    return migrated


def run(postgres_dsn: str) -> None:
    logger.info("Connexion a MongoDB (%s)...", settings.MONGODB_DB_NAME)
    mongo.connect()
    mongo_db = mongo.get_database()

    logger.info("Connexion a PostgreSQL...")
    with psycopg.connect(postgres_dsn or "", row_factory=dict_row) as pg_conn:
        with pg_conn.cursor() as pg_cur:
            users_count = migrate_users(pg_cur, mongo_db)
            logger.info("users : %s ligne(s) migree(s).", users_count)

            cvs_count = migrate_cvs(pg_cur, mongo_db)
            logger.info("cvs (sections imbriquees incluses) : %s ligne(s) migree(s).", cvs_count)

            versions_count = migrate_cv_versions(pg_cur, mongo_db)
            logger.info("cv_versions : %s ligne(s) migree(s).", versions_count)

    logger.info(
        "Migration terminee : %s utilisateur(s), %s CV, %s version(s) de CV.",
        users_count,
        cvs_count,
        versions_count,
    )
    mongo.close()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Migre les donnees PostgreSQL de TunWork vers MongoDB.")
    parser.add_argument(
        "--postgres-dsn",
        default=os.environ.get("POSTGRES_MIGRATION_DSN", ""),
        help=(
            "DSN PostgreSQL source (ex : postgresql://tunwork:tunwork_password@localhost:5432/tunwork). "
            "A defaut : POSTGRES_MIGRATION_DSN, sinon les variables libpq standard "
            "(PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE)."
        ),
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    run(args.postgres_dsn)
