"""Schemas des notifications administrateur (voir app/services/scraping/notifications.py)."""

from datetime import datetime
from typing import Any, Dict, List, Literal

from pydantic import BaseModel, ConfigDict

NotificationLevel = Literal["error", "warning", "info"]


class AdminNotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    level: NotificationLevel
    title: str
    message: str
    context: Dict[str, Any] = {}
    is_read: bool
    created_at: datetime


class PaginatedAdminNotifications(BaseModel):
    items: List[AdminNotificationRead]
    total: int
    page: int
    page_size: int
    unread_count: int
