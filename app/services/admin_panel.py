"""Admin-level reporting, monitoring, and maintenance actions."""

from __future__ import annotations

from app.database.db import Database


class AdminService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def dashboard_summary(self) -> dict:
        total_users = self.db.fetchone("SELECT COUNT(*) AS c FROM users WHERE guest = 0")
        active_users = self.db.fetchone(
            "SELECT COUNT(*) AS c FROM users WHERE date(COALESCE(last_active_at, created_at)) = date('now')"
        )
        total_questions = self.db.fetchone("SELECT COUNT(*) AS c FROM questions")
        approved_questions = self.db.fetchone("SELECT COUNT(*) AS c FROM questions WHERE status = 'approved'")
        active_assignments = self.db.fetchone("SELECT COUNT(*) AS c FROM assignments WHERE status = 'active'")
        top_scores = self.db.fetchall(
            """
            SELECT u.name, u.user_id, u.total_score AS score, u.xp, u.streak
            FROM users u
            ORDER BY u.total_score DESC
            LIMIT 5
            """
        )
        hard_questions = self.db.fetchall(
            """
            SELECT q.topic, q.question_text, m.wrong_count AS wrongs
            FROM mistake_book m
            JOIN questions q ON q.id = m.question_id
            ORDER BY m.wrong_count DESC
            LIMIT 5
            """
        )
        return {
            "total_users": total_users["c"] if total_users else 0,
            "active_users_today": active_users["c"] if active_users else 0,
            "total_questions": total_questions["c"] if total_questions else 0,
            "approved_questions": approved_questions["c"] if approved_questions else 0,
            "active_assignments": active_assignments["c"] if active_assignments else 0,
            "top_scores": [dict(row) for row in top_scores],
            "most_difficult": [dict(row) for row in hard_questions],
        }

    def recent_logs(self, limit: int = 20) -> list[dict]:
        rows = self.db.fetchall(
            """
            SELECT l.*, u.name
            FROM admin_logs l
            JOIN users u ON u.id = l.admin_id
            ORDER BY l.created_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        entries = []
        for row in rows:
            payload = dict(row)
            payload["payload"] = self.db.loads(payload.get("payload"), {}) or {}
            entries.append(payload)
        return entries

    def log_action(self, admin_id: int, action: str, payload: dict | None = None) -> None:
        self.db.execute(
            "INSERT INTO admin_logs(admin_id, action, payload, created_at) VALUES (?, ?, ?, ?)",
            (admin_id, action, self.db.dumps(payload or {}), self.db.now()),
        )
