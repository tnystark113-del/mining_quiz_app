"""Question bank workflow, review metadata, pagination, and CSV helpers."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from app import get_logger, log_major_error, log_minor_error
from app.database.db import Database


QUESTION_SELECT = """
SELECT q.*,
       creator.name AS created_by_name,
       creator.user_id AS created_by_user_id,
       creator.role AS created_by_role,
       approver.name AS approved_by_name,
       approver.user_id AS approved_by_user_id,
       approver.role AS approved_by_role
FROM questions q
LEFT JOIN users creator ON creator.id = q.created_by
LEFT JOIN users approver ON approver.id = q.approved_by
"""


class QuestionManager:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.logger = get_logger(__name__)
        self.last_import_errors: list[str] = []

    def add_question(
        self,
        payload: dict[str, Any],
        created_by: int | None = None,
        approved_by: int | None = None,
    ) -> int:
        normalized = self._normalize_payload(payload)
        creator = self._user_record(created_by)
        creator_role = (creator or {}).get("role")

        if approved_by is not None:
            approver_id = approved_by if normalized["status"] == "approved" else None
        elif creator_role in {"admin", "faculty"}:
            normalized["status"] = "approved"
            approver_id = created_by
        elif creator_role == "student":
            normalized["status"] = "pending"
            approver_id = None
        else:
            approver_id = approved_by if normalized["status"] == "approved" else None

        return self.db.execute(
            f"""
            INSERT INTO questions({", ".join(self._question_columns())})
            VALUES ({", ".join("?" for _ in self._question_columns())})
            """,
            self._question_values(normalized, created_by=created_by, approved_by=approver_id),
        )

    def restore_question(self, snapshot: dict[str, Any]) -> int:
        row = dict(snapshot)
        row["status"] = row.get("status", "pending")
        row["approved_by"] = row.get("approved_by") if row.get("status") == "approved" else None
        return self.db.execute(
            f"""
            INSERT INTO questions({", ".join(self._question_columns(include_id=True))})
            VALUES ({", ".join("?" for _ in self._question_columns(include_id=True))})
            """,
            self._question_values(row, created_by=row.get("created_by"), approved_by=row.get("approved_by"), include_id=True),
        )

    def update_question(
        self,
        question_id: int,
        payload: dict[str, Any],
        approved_by: int | None = None,
    ) -> dict[str, Any]:
        normalized = self._normalize_payload(payload)
        approver_id = approved_by if normalized["status"] == "approved" else None
        self.db.execute(
            """
            UPDATE questions
            SET subject = ?, topic = ?, difficulty = ?, question_text = ?,
                option_a = ?, option_b = ?, option_c = ?, option_d = ?, correct_option = ?,
                explanation = ?, marks = ?, negative_marks = ?, time_limit_sec = ?,
                image_path = ?, tags = ?, question_type = ?, status = ?, approved_by = ?,
                scenario_text = ?, formula_text = ?, numeric_answer = ?, answer_unit = ?,
                tolerance = ?, concept_notes = ?, common_mistakes = ?, shortcut_notes = ?, law_reference = ?
            WHERE id = ?
            """,
            (
                normalized["subject"],
                normalized["topic"],
                normalized["difficulty"],
                normalized["question_text"],
                normalized["option_a"],
                normalized["option_b"],
                normalized["option_c"],
                normalized["option_d"],
                normalized["correct_option"],
                normalized["explanation"],
                normalized["marks"],
                normalized["negative_marks"],
                normalized["time_limit_sec"],
                normalized["image_path"],
                self.db.dumps(normalized["tags"]),
                normalized["question_type"],
                normalized["status"],
                approver_id,
                normalized["scenario_text"],
                normalized["formula_text"],
                normalized["numeric_answer"],
                normalized["answer_unit"],
                normalized["tolerance"],
                normalized["concept_notes"],
                normalized["common_mistakes"],
                normalized["shortcut_notes"],
                normalized["law_reference"],
                question_id,
            ),
        )
        return self.get_question(question_id) or {"id": question_id}

    def get_question(self, question_id: int) -> dict[str, Any] | None:
        row = self.db.fetchone(f"{QUESTION_SELECT} WHERE q.id = ?", (question_id,))
        return self._row_to_dict(row) if row else None

    def list_questions(
        self,
        limit: int | None = None,
        viewer_role: str | None = None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        return self.search(viewer_role=viewer_role, limit=limit, offset=offset)

    def search(
        self,
        keyword: str = "",
        subject: str | None = None,
        topic: str | None = None,
        status: str | None = None,
        difficulty: str | None = None,
        question_type: str | None = None,
        creator_role: str | None = None,
        viewer_role: str | None = None,
        tag: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        sql, params = self._build_search_sql(
            keyword=keyword,
            subject=subject,
            topic=topic,
            status=status,
            difficulty=difficulty,
            question_type=question_type,
            creator_role=creator_role,
            viewer_role=viewer_role,
            tag=tag,
            count_only=False,
        )
        sql += " ORDER BY q.id DESC"
        if limit is not None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([limit, max(offset, 0)])
        rows = self.db.fetchall(sql, params)
        return [self._row_to_dict(row) for row in rows]

    def count_search(
        self,
        keyword: str = "",
        subject: str | None = None,
        topic: str | None = None,
        status: str | None = None,
        difficulty: str | None = None,
        question_type: str | None = None,
        creator_role: str | None = None,
        viewer_role: str | None = None,
        tag: str | None = None,
    ) -> int:
        sql, params = self._build_search_sql(
            keyword=keyword,
            subject=subject,
            topic=topic,
            status=status,
            difficulty=difficulty,
            question_type=question_type,
            creator_role=creator_role,
            viewer_role=viewer_role,
            tag=tag,
            count_only=True,
        )
        row = self.db.fetchone(sql, params)
        return int(row["total"]) if row else 0

    def search_by_ids(self, question_ids: list[int]) -> list[dict[str, Any]]:
        if not question_ids:
            return []
        placeholders = ", ".join("?" for _ in question_ids)
        rows = self.db.fetchall(f"{QUESTION_SELECT} WHERE q.id IN ({placeholders})", question_ids)
        indexed = {row["id"]: self._row_to_dict(row) for row in rows}
        return [indexed[qid] for qid in question_ids if qid in indexed]

    def approved_questions(
        self,
        subject: str | None = None,
        topic: str | None = None,
        question_type: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM questions WHERE status = 'approved'"
        params: list[Any] = []
        if subject:
            sql += " AND subject = ?"
            params.append(subject)
        if topic:
            sql += " AND topic = ?"
            params.append(topic)
        if question_type:
            sql += " AND question_type = ?"
            params.append(question_type)
        sql += " ORDER BY RANDOM()"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)
        rows = self.db.fetchall(sql, params)
        return [self._row_to_dict(row) for row in rows]

    def distinct_values(self, field_name: str) -> list[str]:
        allowed_fields = {"subject", "topic", "difficulty", "status", "question_type"}
        if field_name not in allowed_fields:
            raise ValueError(f"Unsupported question field: {field_name}")
        rows = self.db.fetchall(
            f"SELECT DISTINCT {field_name} AS value FROM questions WHERE {field_name} IS NOT NULL AND TRIM({field_name}) != '' ORDER BY {field_name}"
        )
        return [str(row["value"]) for row in rows]

    def approve_student_submission(self, question_id: int, admin_id: int) -> dict[str, Any]:
        actor = self._user_record(admin_id)
        if not actor or actor.get("role") != "admin":
            raise ValueError("Only admin users can approve pending student submissions.")
        question = self.get_question(question_id)
        if not question:
            raise ValueError("Question not found.")
        if question["status"] != "pending" or question.get("created_by_role") != "student":
            raise ValueError("Only pending student-submitted questions can be approved.")
        self.db.execute(
            "UPDATE questions SET status = 'approved', approved_by = ? WHERE id = ?",
            (admin_id, question_id),
        )
        return self.get_question(question_id) or question

    def set_status(self, question_id: int, status: str, admin_id: int | None = None) -> dict[str, Any]:
        approved_by = admin_id if status == "approved" else None
        self.db.execute(
            "UPDATE questions SET status = ?, approved_by = ? WHERE id = ?",
            (status, approved_by, question_id),
        )
        return self.get_question(question_id) or {"id": question_id, "status": status}

    def delete_question(self, question_id: int, actor_id: int | None = None) -> dict[str, Any]:
        question = self.get_question(question_id)
        if not question:
            raise ValueError("Question not found.")
        if actor_id is not None:
            self._validate_delete_permission(question, actor_id)
        with self.db.connection() as conn:
            for table_name in ["quiz_answers", "bookmarked_questions", "mistake_book", "revision_schedule"]:
                conn.execute(f"DELETE FROM {table_name} WHERE question_id = ?", (question_id,))
            conn.execute("DELETE FROM questions WHERE id = ?", (question_id,))
        return question

    def import_from_csv(self, file_path: Path, created_by: int | None = None) -> int:
        inserted = 0
        self.last_import_errors = []
        with file_path.open("r", encoding="utf-8", newline="") as csv_file:
            for row_number, row in enumerate(csv.DictReader(csv_file), start=2):
                if not row:
                    continue
                try:
                    self.add_question(row, created_by=created_by)
                    inserted += 1
                except Exception as exc:
                    message = f"Row {row_number}: {exc}"
                    self.last_import_errors.append(message)
                    log_minor_error(__name__, "import_from_csv", message, exc if isinstance(exc, ValueError) else None)
        return inserted

    def export_to_csv(self, output_path: Path, rows: list[dict[str, Any]] | None = None) -> Path:
        export_rows = rows if rows is not None else self.list_questions()
        fieldnames = self.csv_template_headers(include_identifiers=True)
        with output_path.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
            writer.writeheader()
            for row in export_rows:
                serializable = dict(row)
                serializable["tags"] = self._tags_to_csv_value(serializable.get("tags", []))
                writer.writerow({field: serializable.get(field, "") for field in fieldnames})
        return output_path

    def export_template(self, output_path: Path) -> Path:
        with output_path.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=self.csv_template_headers())
            writer.writeheader()
        return output_path

    def csv_template_headers(self, include_identifiers: bool = False) -> list[str]:
        headers = [
            "subject",
            "topic",
            "difficulty",
            "question_type",
            "status",
            "question_text",
            "scenario_text",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
            "correct_option",
            "numeric_answer",
            "answer_unit",
            "tolerance",
            "formula_text",
            "explanation",
            "concept_notes",
            "common_mistakes",
            "shortcut_notes",
            "law_reference",
            "marks",
            "negative_marks",
            "time_limit_sec",
            "image_path",
            "tags",
        ]
        if include_identifiers:
            return ["id", *headers, "created_by", "approved_by", "created_at"]
        return headers

    def _build_search_sql(
        self,
        *,
        keyword: str = "",
        subject: str | None = None,
        topic: str | None = None,
        status: str | None = None,
        difficulty: str | None = None,
        question_type: str | None = None,
        creator_role: str | None = None,
        viewer_role: str | None = None,
        tag: str | None = None,
        count_only: bool = False,
    ) -> tuple[str, list[Any]]:
        if count_only:
            sql = """
            SELECT COUNT(*) AS total
            FROM questions q
            LEFT JOIN users creator ON creator.id = q.created_by
            LEFT JOIN users approver ON approver.id = q.approved_by
            WHERE 1=1
            """
        else:
            sql = QUESTION_SELECT + " WHERE 1=1"
        params: list[Any] = []
        if viewer_role is not None and viewer_role not in {"admin", "faculty"}:
            sql += " AND q.status = 'approved'"
        if keyword:
            like_value = f"%{self._sanitize_search_text(keyword)}%"
            sql += (
                " AND (q.question_text LIKE ? OR q.explanation LIKE ? OR q.tags LIKE ? "
                "OR q.concept_notes LIKE ? OR q.common_mistakes LIKE ? OR q.scenario_text LIKE ?)"
            )
            params.extend([like_value] * 6)
        if tag:
            sql += " AND q.tags LIKE ?"
            params.append(f"%{self._sanitize_search_text(tag)}%")
        if subject:
            sql += " AND q.subject = ?"
            params.append(subject)
        if topic:
            sql += " AND q.topic = ?"
            params.append(topic)
        if status:
            sql += " AND q.status = ?"
            params.append(status)
        if difficulty:
            sql += " AND q.difficulty = ?"
            params.append(difficulty)
        if question_type:
            sql += " AND q.question_type = ?"
            params.append(question_type)
        if creator_role:
            sql += " AND creator.role = ?"
            params.append(creator_role)
        return sql, params

    def _normalize_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        question_type = self._sanitize_text(payload.get("question_type", "mcq"), "question_type", 32).lower() or "mcq"
        normalized = {
            "subject": self._sanitize_text(payload.get("subject", ""), "subject", 120),
            "topic": self._sanitize_text(payload.get("topic", ""), "topic", 120),
            "difficulty": self._sanitize_text(payload.get("difficulty", "medium"), "difficulty", 24).lower() or "medium",
            "question_type": question_type,
            "status": self._sanitize_text(payload.get("status", "pending"), "status", 24).lower() or "pending",
            "question_text": self._sanitize_text(payload.get("question_text", ""), "question_text", 4000, allow_multiline=True),
            "scenario_text": self._sanitize_text(payload.get("scenario_text", ""), "scenario_text", 4000, allow_multiline=True),
            "option_a": self._sanitize_text(payload.get("option_a", ""), "option_a", 500, allow_multiline=True),
            "option_b": self._sanitize_text(payload.get("option_b", ""), "option_b", 500, allow_multiline=True),
            "option_c": self._sanitize_text(payload.get("option_c", ""), "option_c", 500, allow_multiline=True),
            "option_d": self._sanitize_text(payload.get("option_d", ""), "option_d", 500, allow_multiline=True),
            "correct_option": self._sanitize_text(payload.get("correct_option", ""), "correct_option", 2).upper(),
            "numeric_answer": self._sanitize_text(payload.get("numeric_answer", ""), "numeric_answer", 120),
            "answer_unit": self._sanitize_text(payload.get("answer_unit", ""), "answer_unit", 60),
            "tolerance": self._coerce_float(payload.get("tolerance", 0), 0.0),
            "formula_text": self._sanitize_text(payload.get("formula_text", ""), "formula_text", 2000, allow_multiline=True),
            "explanation": self._sanitize_text(payload.get("explanation", ""), "explanation", 3000, allow_multiline=True),
            "concept_notes": self._sanitize_text(payload.get("concept_notes", ""), "concept_notes", 2000, allow_multiline=True),
            "common_mistakes": self._sanitize_text(payload.get("common_mistakes", ""), "common_mistakes", 2000, allow_multiline=True),
            "shortcut_notes": self._sanitize_text(payload.get("shortcut_notes", ""), "shortcut_notes", 2000, allow_multiline=True),
            "law_reference": self._sanitize_text(payload.get("law_reference", ""), "law_reference", 1000, allow_multiline=True),
            "marks": self._coerce_float(payload.get("marks", 1), 1.0),
            "negative_marks": self._coerce_float(payload.get("negative_marks", 0.25), 0.25),
            "time_limit_sec": self._coerce_int(payload.get("time_limit_sec", 60), 60),
            "image_path": self._sanitize_path(payload.get("image_path", "")),
            "tags": self._normalize_tags(payload.get("tags", [])),
        }

        required_common = ["subject", "topic", "question_text"]
        missing_common = [field for field in required_common if not normalized[field]]
        if missing_common:
            raise ValueError(f"Missing required question fields: {', '.join(missing_common)}")
        if normalized["marks"] <= 0:
            raise ValueError("Marks must be greater than 0.")
        if normalized["negative_marks"] < 0:
            raise ValueError("Negative marks cannot be less than 0.")
        if normalized["time_limit_sec"] <= 0:
            raise ValueError("Time limit must be greater than 0 seconds.")

        if question_type in {"mcq", "case_study"}:
            required_options = ["option_a", "option_b", "option_c", "option_d", "correct_option"]
            missing_options = [field for field in required_options if not normalized[field]]
            if missing_options:
                raise ValueError(f"Missing required option fields: {', '.join(missing_options)}")
            if normalized["correct_option"] not in {"A", "B", "C", "D"}:
                raise ValueError("Correct option must be one of A, B, C, or D.")
            if question_type == "case_study" and not normalized["scenario_text"]:
                raise ValueError("Case study questions require scenario text.")
        elif question_type == "numerical":
            if not normalized["numeric_answer"]:
                raise ValueError("Numerical questions require a numeric answer.")
        else:
            raise ValueError(f"Unsupported question type: {question_type}")
        return normalized

    def _question_columns(self, include_id: bool = False) -> list[str]:
        columns = [
            "subject",
            "topic",
            "difficulty",
            "question_text",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
            "correct_option",
            "explanation",
            "marks",
            "negative_marks",
            "time_limit_sec",
            "image_path",
            "tags",
            "question_type",
            "status",
            "created_by",
            "approved_by",
            "created_at",
            "scenario_text",
            "formula_text",
            "numeric_answer",
            "answer_unit",
            "tolerance",
            "concept_notes",
            "common_mistakes",
            "shortcut_notes",
            "law_reference",
        ]
        return ["id", *columns] if include_id else columns

    def _question_values(
        self,
        payload: dict[str, Any],
        *,
        created_by: int | None,
        approved_by: int | None,
        include_id: bool = False,
    ) -> tuple[Any, ...]:
        values: list[Any] = []
        if include_id:
            values.append(payload.get("id"))
        values.extend(
            [
                payload["subject"],
                payload["topic"],
                payload["difficulty"],
                payload["question_text"],
                payload.get("option_a", ""),
                payload.get("option_b", ""),
                payload.get("option_c", ""),
                payload.get("option_d", ""),
                payload.get("correct_option", ""),
                payload.get("explanation", ""),
                float(payload.get("marks") or 1),
                float(payload.get("negative_marks") or 0),
                int(float(payload.get("time_limit_sec") or 60)),
                payload.get("image_path") or None,
                self.db.dumps(payload.get("tags", [])),
                payload.get("question_type", "mcq"),
                payload.get("status", "pending"),
                created_by,
                approved_by,
                payload.get("created_at") or self.db.now(),
                payload.get("scenario_text", ""),
                payload.get("formula_text", ""),
                payload.get("numeric_answer", ""),
                payload.get("answer_unit", ""),
                float(payload.get("tolerance") or 0),
                payload.get("concept_notes", ""),
                payload.get("common_mistakes", ""),
                payload.get("shortcut_notes", ""),
                payload.get("law_reference", ""),
            ]
        )
        return tuple(values)

    @staticmethod
    def _coerce_float(value: Any, default: float) -> float:
        if value in (None, ""):
            return default
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError("Expected a valid numeric value.") from exc

    @staticmethod
    def _coerce_int(value: Any, default: int) -> int:
        if value in (None, ""):
            return default
        try:
            return int(float(value))
        except (TypeError, ValueError) as exc:
            raise ValueError("Expected a valid integer value.") from exc

    def _normalize_tags(self, value: Any) -> list[str]:
        if isinstance(value, list):
            items = value
        elif isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("[") and stripped.endswith("]"):
                try:
                    parsed = json.loads(stripped)
                    items = parsed if isinstance(parsed, list) else [str(parsed)]
                except json.JSONDecodeError:
                    items = [part.strip() for part in stripped.split(",")]
            else:
                items = [part.strip() for part in stripped.split(",")]
        else:
            items = [str(value)]
        tags = [self._sanitize_text(item, "tag", 40) for item in items if str(item).strip()]
        if len(tags) > 15:
            raise ValueError("No more than 15 tags are allowed.")
        return tags

    def _row_to_dict(self, row: Any) -> dict[str, Any]:
        payload = dict(row)
        payload["tags"] = self._normalize_tags(payload.get("tags", []))
        payload["created_by_name"] = payload.get("created_by_name") or "System"
        payload["created_by_role"] = payload.get("created_by_role") or "system"
        payload["created_by_user_id"] = payload.get("created_by_user_id") or ""
        payload["approved_by_name"] = payload.get("approved_by_name") or ""
        payload["approved_by_role"] = payload.get("approved_by_role") or ""
        payload["approved_by_user_id"] = payload.get("approved_by_user_id") or ""
        return payload

    def _validate_delete_permission(self, question: dict[str, Any], actor_id: int) -> None:
        actor = self._user_record(actor_id)
        if not actor:
            raise ValueError("User not found.")
        actor_role = actor["role"]
        if actor_role == "admin":
            return
        if actor_role != "faculty":
            raise ValueError("Only faculty or admin users can delete questions.")
        if question["status"] == "pending" and question.get("created_by_role") == "student":
            raise ValueError("Only admin users can reject pending student submissions.")
        if question.get("created_by") != actor_id:
            raise ValueError("Faculty can delete only the questions they created.")

    def _user_record(self, user_id: int | None) -> dict[str, Any] | None:
        if user_id is None:
            return None
        row = self.db.fetchone("SELECT id, user_id, name, role FROM users WHERE id = ?", (user_id,))
        return dict(row) if row else None

    @staticmethod
    def _sanitize_search_text(value: str) -> str:
        return str(value or "").replace("\x00", "").strip()[:120]

    def _sanitize_text(self, value: Any, field_name: str, max_length: int, allow_multiline: bool = False) -> str:
        text = str(value or "").replace("\x00", "").strip()
        if not allow_multiline:
            text = " ".join(text.split())
        if len(text) > max_length:
            raise ValueError(f"{field_name.replace('_', ' ').title()} is too long.")
        return text

    def _sanitize_path(self, value: Any) -> str | None:
        text = self._sanitize_text(value or "", "image_path", 260)
        if not text:
            return None
        return text

    @staticmethod
    def _tags_to_csv_value(tags: Any) -> str:
        if isinstance(tags, list):
            return ", ".join(str(tag) for tag in tags)
        return str(tags or "")
