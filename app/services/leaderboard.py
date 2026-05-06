"""Leaderboard computation for multiple periods, subjects, batches, and LAN snapshots."""

from __future__ import annotations

from app.database.db import Database


class LeaderboardService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def refresh(self, period: str = "all_time", subject: str | None = None, batch_id: int | None = None) -> None:
        where_clauses = []
        params: list[object] = []
        if subject:
            where_clauses.append("subject = ?")
            params.append(subject)
        if batch_id:
            where_clauses.append("batch_id = ?")
            params.append(batch_id)
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        rows = self.db.fetchall(
            f"""
            SELECT user_id, SUM(score) AS points
            FROM quiz_results
            {where_sql}
            GROUP BY user_id
            ORDER BY points DESC
            """,
            params,
        )
        self.db.execute(
            "DELETE FROM leaderboard WHERE period = ? AND COALESCE(subject, '') = COALESCE(?, '') AND COALESCE(batch_id, 0) = COALESCE(?, 0)",
            (period, subject, batch_id),
        )
        self.db.executemany(
            """
            INSERT INTO leaderboard(user_id, period, subject, batch_id, points, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (row["user_id"], period, subject, batch_id, row["points"] or 0, self.db.now())
                for row in rows
            ],
        )

    def get_top(self, period: str = "all_time", limit: int = 20, batch_id: int | None = None):
        params: list[object] = [period]
        batch_sql = ""
        if batch_id is not None:
            batch_sql = " AND COALESCE(l.batch_id, 0) = COALESCE(?, 0)"
            params.append(batch_id)
        params.append(limit)
        rows = self.db.fetchall(
            f"""
            SELECT l.points, u.name, u.user_id, u.role, u.badges, u.avatar_color, COALESCE(b.name, '') AS batch_name
            FROM leaderboard l
            JOIN users u ON u.id = l.user_id
            LEFT JOIN batches b ON b.id = u.batch_id
            WHERE l.period = ? {batch_sql}
            ORDER BY l.points DESC
            LIMIT ?
            """,
            params,
        )
        return [dict(row) for row in rows]

    def podium(self, period: str = "all_time", batch_id: int | None = None) -> list[dict]:
        return self.get_top(period=period, limit=3, batch_id=batch_id)

    def user_rank(self, user_id: int, period: str = "all_time", batch_id: int | None = None) -> int | None:
        rows = self.get_top(period=period, limit=1000, batch_id=batch_id)
        for index, row in enumerate(rows, start=1):
            user = self.db.fetchone("SELECT user_id FROM users WHERE id = ?", (user_id,))
            if user and row["user_id"] == user["user_id"]:
                return index
        return None

    def store_lan_snapshot(self, source_name: str, payload: dict) -> None:
        self.db.execute(
            "INSERT INTO lan_snapshots(source_name, payload, received_at) VALUES (?, ?, ?)",
            (source_name, self.db.dumps(payload), self.db.now()),
        )

    def recent_lan_snapshots(self) -> list[dict]:
        rows = self.db.fetchall("SELECT * FROM lan_snapshots ORDER BY received_at DESC LIMIT 10")
        snapshots = []
        for row in rows:
            payload = dict(row)
            payload["payload"] = self.db.loads(payload["payload"], {}) or {}
            snapshots.append(payload)
        return snapshots
