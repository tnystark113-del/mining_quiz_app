"""PDF report generation and operational activity reporting."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPageSize, QPdfWriter, QTextDocument

from app.config import CERTIFICATE_DIR, REPORT_DIR
from app.database.db import Database


class ReportService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def generate_user_report(self, user_id: int, output_path: Path | None = None) -> Path:
        user = self.db.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))
        if not user:
            raise ValueError("User not found.")
        results = self.db.fetchall(
            "SELECT * FROM quiz_results WHERE user_id = ? ORDER BY attempted_at DESC LIMIT 10",
            (user_id,),
        )
        destination = output_path or REPORT_DIR / f"{user['user_id']}_performance_report.pdf"
        html = self._report_html(user, results)
        self._write_html_pdf(destination, html)
        return destination

    def generate_certificate(self, user_id: int, title: str, reason: str, output_path: Path | None = None) -> Path:
        user = self.db.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))
        if not user:
            raise ValueError("User not found.")
        destination = output_path or CERTIFICATE_DIR / f"{user['user_id']}_{title.lower().replace(' ', '_')}.pdf"
        writer = QPdfWriter(str(destination))
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        painter = QPainter(writer)
        painter.fillRect(0, 0, writer.width(), writer.height(), QColor("#0F172A"))
        painter.setPen(QColor("#E2E8F0"))

        title_font = QFont("Segoe UI", 26, QFont.Weight.Bold)
        painter.setFont(title_font)
        painter.drawText(QRectF(0, 120, writer.width(), 80), Qt.AlignmentFlag.AlignCenter, "Certificate of Achievement")

        painter.setFont(QFont("Segoe UI", 18, QFont.Weight.DemiBold))
        painter.drawText(QRectF(0, 240, writer.width(), 50), Qt.AlignmentFlag.AlignCenter, user["name"])

        painter.setFont(QFont("Segoe UI", 12))
        painter.drawText(
            QRectF(100, 330, writer.width() - 200, 100),
            Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
            f"{title}\n\nAwarded for: {reason}",
        )
        painter.setPen(QColor("#2563EB"))
        painter.drawRoundedRect(120, 90, writer.width() - 240, writer.height() - 220, 24, 24)
        painter.end()

        self.db.execute(
            "INSERT INTO certificates(user_id, title, reason, file_path, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, title, reason, str(destination), self.db.now()),
        )
        return destination

    def recent_certificates(self) -> list[dict]:
        rows = self.db.fetchall("SELECT * FROM certificates ORDER BY created_at DESC LIMIT 10")
        return [dict(row) for row in rows]

    def activity_entries(self, limit: int = 100, category: str | None = None) -> list[dict]:
        rows = self.db.fetchall(
            """
            SELECT l.id, l.action, l.payload, l.created_at,
                   u.name AS actor_name, u.user_id AS actor_user_id, u.role AS actor_role
            FROM admin_logs l
            JOIN users u ON u.id = l.admin_id
            ORDER BY l.created_at DESC
            """
        )
        entries: list[dict] = []
        for row in rows:
            payload = dict(row)
            payload["payload"] = self.db.loads(payload.get("payload"), {}) or {}
            payload["category"] = self._activity_category(payload["action"], payload["actor_role"])
            payload["summary"] = self._activity_summary(payload)
            if category and payload["category"] != category:
                continue
            entries.append(payload)
            if len(entries) >= limit:
                break
        return entries

    def activity_summary(self) -> dict[str, int]:
        entries = self.activity_entries(limit=5000)
        summary = {
            "approvals": 0,
            "rejections": 0,
            "deletions": 0,
            "faculty_uploads": 0,
            "student_submissions": 0,
        }
        for entry in entries:
            category = entry["category"]
            if category == "approvals":
                summary["approvals"] += 1
            elif category == "rejections":
                summary["rejections"] += 1
            elif category == "deletions":
                summary["deletions"] += 1
            elif category == "faculty_uploads":
                summary["faculty_uploads"] += 1
            elif category == "student_submissions":
                summary["student_submissions"] += 1
        return summary

    def _write_html_pdf(self, output_path: Path, html: str) -> None:
        writer = QPdfWriter(str(output_path))
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        document = QTextDocument()
        document.setHtml(html)
        document.print(writer)

    @staticmethod
    def _activity_category(action: str, actor_role: str) -> str:
        if action == "question_approved":
            return "approvals"
        if action == "question_rejected":
            return "rejections"
        if action == "question_deleted":
            return "deletions"
        if action == "question_submitted":
            return "student_submissions"
        if actor_role == "faculty" and action in {"question_created", "question_import"}:
            return "faculty_uploads"
        return "other"

    @staticmethod
    def _activity_summary(entry: dict) -> str:
        payload = entry.get("payload", {}) or {}
        question_id = payload.get("question_id")
        subject = payload.get("subject", "")
        topic = payload.get("topic", "")
        fragments = [fragment for fragment in [f"Q#{question_id}" if question_id else "", subject, topic] if fragment]
        detail = " | ".join(fragments)
        action = entry["action"]
        if action == "question_submitted":
            return detail or "Student submitted a question for approval."
        if action == "question_created":
            return detail or "Question was added directly to the bank."
        if action == "question_approved":
            return detail or "Pending student submission approved."
        if action == "question_rejected":
            return detail or "Pending student submission rejected."
        if action == "question_deleted":
            return detail or "Question deleted from the bank."
        if action == "question_import":
            count = payload.get("count", 0)
            return f"Imported {count} questions."
        return detail or action.replace("_", " ").title()

    @staticmethod
    def _report_html(user, results) -> str:
        rows_html = "".join(
            f"""
            <tr>
                <td>{row['attempted_at']}</td>
                <td>{row['quiz_type']}</td>
                <td>{row['score']}</td>
                <td>{row['accuracy']}%</td>
                <td>{row['correct_count']}</td>
                <td>{row['wrong_count']}</td>
            </tr>
            """
            for row in results
        )
        return f"""
        <html>
            <body style="font-family: Segoe UI; background: #0F172A; color: #E2E8F0; padding: 24px;">
                <h1 style="color: #2563EB;">Mining Exam Prep Report</h1>
                <h2>{user['name']} ({user['user_id']})</h2>
                <p>Role: {user['role']} | XP: {user['xp']} | Streak: {user['streak']}</p>
                <table style="width: 100%; border-collapse: collapse;">
                    <thead>
                        <tr>
                            <th align="left">Date</th>
                            <th align="left">Quiz Type</th>
                            <th align="left">Score</th>
                            <th align="left">Accuracy</th>
                            <th align="left">Correct</th>
                            <th align="left">Wrong</th>
                        </tr>
                    </thead>
                    <tbody>{rows_html}</tbody>
                </table>
            </body>
        </html>
        """
