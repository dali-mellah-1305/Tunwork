"""Modele de domaine notification administrateur (collection `admin_notifications`).

Systeme in-app minimal : aucun canal de notification n'existait dans le
projet avant le scraping (ni email, ni push). `message` est un texte destine
a un humain, jamais une trace technique (voir `app/services/scraping/notifications.py`).
"""

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict

LEVEL_ERROR = "error"
LEVEL_WARNING = "warning"
LEVEL_INFO = "info"


class AdminNotification(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    level: str
    title: str
    message: str
    context: Dict[str, Any] = {}
    is_read: bool = False
    created_at: datetime

    @classmethod
    def from_document(cls, document: Dict[str, Any]) -> "AdminNotification":
        flat = {key: value for key, value in document.items() if key != "_id"}
        return cls(id=document["_id"], **flat)

    def to_document(self) -> Dict[str, Any]:
        return {
            "_id": self.id,
            "level": self.level,
            "title": self.title,
            "message": self.message,
            "context": self.context,
            "is_read": self.is_read,
            "created_at": self.created_at,
        }
