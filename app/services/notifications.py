"""Notification scheduling and retrieval module."""

from __future__ import annotations

from app import get_logger
from app.database.db import Database


class NotificationService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.logger = get_logger(__name__)

    def create(
        self,
        user_id: int,
        title: str,
        body: str,
        category: str,
        trigger_at: str | None = None,
        action_url: str = "",
        priority: str = "normal",
    ) -> None:
        self.db.execute(
            """
            INSERT INTO notifications(user_id, title, body, category, trigger_at, action_url, priority, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, title, body, category, trigger_at, action_url, priority, self.db.now()),
        )
        self.logger.info("Notification created for user_id=%s title=%s", user_id, title)

    def unread_for_user(self, user_id: int) -> list[dict]:
        rows = self.db.fetchall(
            "SELECT * FROM notifications WHERE user_id = ? AND is_read = 0 ORDER BY created_at DESC",
            (user_id,),
        )
        return [dict(row) for row in rows]

    def recent_for_user(self, user_id: int, limit: int = 20) -> list[dict]:
        rows = self.db.fetchall(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        )
        return [dict(row) for row in rows]

    def broadcast(self, title: str, body: str, category: str, *, role: str | None = None, priority: str = "normal") -> int:
        if role:
            recipients = self.db.fetchall("SELECT id FROM users WHERE role = ?", (role,))
        else:
            recipients = self.db.fetchall("SELECT id FROM users")
        count = 0
        for row in recipients:
            self.create(row["id"], title, body, category, priority=priority)
            count += 1
        return count

    def mark_read(self, notification_id: int) -> None:
        self.db.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))
