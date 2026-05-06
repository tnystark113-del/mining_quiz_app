"""Faculty and admin batch management, assignments, and monitoring."""

from __future__ import annotations

from typing import Any

from app.database.db import Database


class FacultyService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create_batch(self, name: str, batch_type: str, department: str, description: str = "") -> int:
        return self.db.execute(
            """
            INSERT INTO batches(name, batch_type, department, description, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name.strip(), batch_type.strip(), department.strip(), description.strip(), self.db.now()),
        )

    def list_batches(self) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            """
            SELECT b.*, COUNT(u.id) AS member_count
            FROM batches b
            LEFT JOIN users u ON u.batch_id = b.id
            GROUP BY b.id
            ORDER BY b.name
            """
        )
        return [dict(row) for row in rows]

    def assign_user_to_batch(self, user_id: int, batch_id: int | None, department: str = "") -> None:
        self.db.execute(
            "UPDATE users SET batch_id = ?, department = ? WHERE id = ?",
            (batch_id, department.strip(), user_id),
        )

    def create_assignment(
        self,
        title: str,
        created_by: int,
        quiz_type: str,
        question_limit: int,
        batch_id: int | None = None,
        subject: str | None = None,
        topic: str | None = None,
        question_ids: list[int] | None = None,
        due_at: str | None = None,
        instructions: str = "",
        status: str = "active",
    ) -> int:
        return self.db.execute(
            """
            INSERT INTO assignments(
                title, batch_id, created_by, subject, topic, quiz_type, question_limit,
                question_ids, due_at, instructions, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                title.strip(),
                batch_id,
                created_by,
                subject,
                topic,
                quiz_type,
                question_limit,
                self.db.dumps(question_ids or []),
                due_at,
                instructions.strip(),
                status,
                self.db.now(),
            ),
        )

    def list_assignments(self, status: str | None = None) -> list[dict[str, Any]]:
        sql = """
            SELECT a.*, b.name AS batch_name, u.name AS creator_name
            FROM assignments a
            LEFT JOIN batches b ON b.id = a.batch_id
            JOIN users u ON u.id = a.created_by
            WHERE 1=1
        """
        params: list[Any] = []
        if status:
            sql += " AND a.status = ?"
            params.append(status)
        rows = self.db.fetchall(sql + " ORDER BY a.created_at DESC", params)
        assignments = []
        for row in rows:
            payload = dict(row)
            payload["question_ids"] = self.db.loads(payload.get("question_ids"), []) or []
            assignments.append(payload)
        return assignments

    def submissions_summary(self, assignment_id: int) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            """
            SELECT s.submitted_at, r.score, r.accuracy, u.name, u.user_id
            FROM assignment_submissions s
            JOIN quiz_results r ON r.id = s.result_id
            JOIN users u ON u.id = s.user_id
            WHERE s.assignment_id = ?
            ORDER BY s.submitted_at DESC
            """,
            (assignment_id,),
        )
        return [dict(row) for row in rows]

    def faculty_overview(self) -> dict[str, Any]:
        batch_count = self.db.fetchone("SELECT COUNT(*) AS count FROM batches")
        assignment_count = self.db.fetchone("SELECT COUNT(*) AS count FROM assignments")
        active_assignment_count = self.db.fetchone("SELECT COUNT(*) AS count FROM assignments WHERE status = 'active'")
        return {
            "batches": batch_count["count"] if batch_count else 0,
            "assignments": assignment_count["count"] if assignment_count else 0,
            "active_assignments": active_assignment_count["count"] if active_assignment_count else 0,
        }
