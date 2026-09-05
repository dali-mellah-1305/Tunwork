"""Notifications administrateur (systeme in-app minimal, voir plan_scraping.md section 10).

Aucun canal de notification n'existait dans le projet (ni email, ni push) :
ce module cree une collection `admin_notifications` et l'API minimale pour la
consulter. `message` est toujours un texte destine a un humain ; le detail
technique complet part dans les logs (`logger.exception`), jamais dans le
contenu d'une notification.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from pymongo import ReturnDocument
from pymongo.database import Database

from app.models_mongo.admin_notification import LEVEL_ERROR, LEVEL_WARNING, AdminNotification
from app.models_mongo.counters import next_id
from app.models_mongo.scraping_run import ScrapingRun


def notify(
    db: Database,
    level: str,
    title: str,
    message: str,
    context: Optional[Dict[str, Any]] = None,
) -> AdminNotification:
    now = datetime.now(timezone.utc)
    document = {
        "_id": next_id(db, "admin_notifications"),
        "level": level,
        "title": title,
        "message": message,
        "context": context or {},
        "is_read": False,
        "created_at": now,
    }
    db.admin_notifications.insert_one(document)
    return AdminNotification.from_document(document)


def notify_run_failed(db: Database, run: ScrapingRun, source_label: str, error_message: str, error_type: str) -> None:
    notify(
        db,
        LEVEL_ERROR,
        f"Scraping {source_label} echoue",
        error_message,
        context={"source": run.source, "run_id": run.id, "error_type": error_type},
    )


def notify_run_partial_success(db: Database, run: ScrapingRun, source_label: str) -> None:
    notify(
        db,
        LEVEL_WARNING,
        f"Scraping {source_label} termine avec des erreurs",
        (
            f"{run.offers_created + run.offers_updated} offres importees, "
            f"{run.offers_failed} offre(s) non traitee(s)."
        ),
        context={"source": run.source, "run_id": run.id},
    )


def list_notifications(
    db: Database, page: int, page_size: int, unread_only: bool = False
) -> Tuple[List[AdminNotification], int]:
    query: Dict[str, Any] = {"is_read": False} if unread_only else {}
    total = db.admin_notifications.count_documents(query)
    cursor = (
        db.admin_notifications.find(query)
        .sort("created_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return [AdminNotification.from_document(document) for document in cursor], total


def unread_count(db: Database) -> int:
    return db.admin_notifications.count_documents({"is_read": False})


def mark_read(db: Database, notification_id: int) -> Optional[AdminNotification]:
    document = db.admin_notifications.find_one_and_update(
        {"_id": notification_id},
        {"$set": {"is_read": True}},
        return_document=ReturnDocument.AFTER,
    )
    return AdminNotification.from_document(document) if document else None
