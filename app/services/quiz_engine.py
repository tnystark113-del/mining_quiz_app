"""Real quiz session management, scoring, persistence, and review."""

from __future__ import annotations

import random
from datetime import UTC, datetime
from typing import Any

from app.database.db import Database


class QuizEngine:
    def __init__(self, db: Database) -> None:
        self.db = db

    def build_test(
        self,
        quiz_type: str,
        subject: str | None = None,
        topic: str | None = None,
        limit: int = 25,
        question_ids: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        if question_ids:
            placeholders = ", ".join("?" for _ in question_ids)
            rows = self.db.fetchall(
                f"SELECT * FROM questions WHERE status = 'approved' AND id IN ({placeholders})",
                question_ids,
            )
            ordered = {row["id"]: dict(row) for row in rows}
            questions = [ordered[qid] for qid in question_ids if qid in ordered]
        else:
            sql = "SELECT * FROM questions WHERE status = 'approved'"
            params: list[object] = []
            if subject:
                sql += " AND subject = ?"
                params.append(subject)
            if topic:
                sql += " AND topic = ?"
                params.append(topic)
            sql += " ORDER BY RANDOM() LIMIT ?"
            params.append(limit)
            questions = [dict(row) for row in self.db.fetchall(sql, params)]

        for question in questions:
            options = [
                ("A", question.get("option_a", "")),
                ("B", question.get("option_b", "")),
                ("C", question.get("option_c", "")),
                ("D", question.get("option_d", "")),
            ]
            if question.get("question_type") in {"mcq", "case_study"}:
                random.shuffle(options)
            question["shuffled_options"] = [
                {"key": key, "text": text}
                for key, text in options
                if str(text).strip()
            ]
            question["tags"] = self.db.loads(question.get("tags"), []) or []
        return questions

    def create_session(
        self,
        user_id: int,
        quiz_type: str,
        subject: str | None = None,
        topic: str | None = None,
        limit: int = 25,
        question_ids: list[int] | None = None,
        assignment_id: int | None = None,
    ) -> dict[str, Any]:
        questions = self.build_test(
            quiz_type=quiz_type,
            subject=subject,
            topic=topic,
            limit=limit,
            question_ids=question_ids,
        )
        if not questions:
            raise ValueError("No approved questions are available for this quiz.")

        duration_limit_sec = sum(max(int(question.get("time_limit_sec") or 60), 15) for question in questions)
        state = {
            "current_index": 0,
            "remaining_sec": duration_limit_sec,
            "questions": questions,
            "answers": {},
            "visited": [0],
            "started_at": self.db.now(),
        }
        session_id = self.db.execute(
            """
            INSERT INTO quiz_sessions(
                user_id, quiz_type, subject, topic, assignment_id, total_questions,
                duration_limit_sec, session_data, status, started_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                quiz_type,
                subject,
                topic,
                assignment_id,
                len(questions),
                duration_limit_sec,
                self.db.dumps(state),
                "in_progress",
                self.db.now(),
                self.db.now(),
            ),
        )
        return self.load_session(session_id)

    def get_active_session_for_user(self, user_id: int) -> dict[str, Any] | None:
        row = self.db.fetchone(
            """
            SELECT * FROM quiz_sessions
            WHERE user_id = ? AND status = 'in_progress'
            ORDER BY updated_at DESC
            LIMIT 1
            """,
            (user_id,),
        )
        return self._row_to_session(row) if row else None

    def load_session(self, session_id: int) -> dict[str, Any]:
        row = self.db.fetchone("SELECT * FROM quiz_sessions WHERE id = ?", (session_id,))
        if not row:
            raise ValueError("Quiz session not found.")
        return self._row_to_session(row)

    def save_session_state(
        self,
        session_id: int,
        state: dict[str, Any],
        status: str = "in_progress",
    ) -> dict[str, Any]:
        self.db.execute(
            "UPDATE quiz_sessions SET session_data = ?, status = ?, updated_at = ? WHERE id = ?",
            (self.db.dumps(state), status, self.db.now(), session_id),
        )
        return self.load_session(session_id)

    def record_response(
        self,
        session_id: int,
        question_id: int,
        *,
        selected_option: str | None = None,
        numeric_answer: str | None = None,
        unit_answer: str | None = None,
        is_bookmarked: bool | None = None,
        marked_for_review: bool | None = None,
        time_spent_sec: int | None = None,
        current_index: int | None = None,
        remaining_sec: int | None = None,
    ) -> dict[str, Any]:
        session = self.load_session(session_id)
        state = session["state"]
        key = str(question_id)
        answer_state = dict(state["answers"].get(key, {}))
        if selected_option is not None:
            answer_state["selected_option"] = selected_option
        if numeric_answer is not None:
            answer_state["numeric_answer"] = numeric_answer.strip()
        if unit_answer is not None:
            answer_state["unit_answer"] = unit_answer.strip()
        if is_bookmarked is not None:
            answer_state["is_bookmarked"] = bool(is_bookmarked)
        if marked_for_review is not None:
            answer_state["marked_for_review"] = bool(marked_for_review)
        if time_spent_sec is not None:
            answer_state["time_spent_sec"] = max(int(time_spent_sec), 0)
        state["answers"][key] = answer_state
        if current_index is not None:
            state["current_index"] = max(int(current_index), 0)
        if remaining_sec is not None:
            state["remaining_sec"] = max(int(remaining_sec), 0)
        return self.save_session_state(session_id, state)

    def submit_session(self, session_id: int) -> dict[str, Any]:
        session = self.load_session(session_id)
        state = session["state"]
        questions = state["questions"]
        summary = self.evaluate(questions, state["answers"])
        result_id = self.db.execute(
            """
            INSERT INTO quiz_results(
                session_id, user_id, quiz_type, subject, topic, score, correct_count,
                wrong_count, skipped_count, total_questions, accuracy, speed_qpm,
                duration_sec, rank_at_time, wrong_topics, wrong_question_ids,
                bookmarked_count, attempted_at, assignment_id, batch_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session["id"],
                session["user_id"],
                session["quiz_type"],
                session["subject"],
                session["topic"],
                summary["score"],
                summary["correct_count"],
                summary["wrong_count"],
                summary["skipped_count"],
                summary["total_questions"],
                summary["accuracy"],
                round(summary["attempted_count"] / max(summary["duration_sec"] / 60, 1), 2),
                summary["duration_sec"],
                0,
                self.db.dumps(summary["wrong_topics"]),
                self.db.dumps(summary["wrong_question_ids"]),
                summary["bookmarked_count"],
                self.db.now(),
                session["assignment_id"],
                self._user_batch_id(session["user_id"]),
            ),
        )
        self._store_answer_review_rows(result_id, session["id"], questions, state["answers"])
        self._update_learning_records(session["user_id"], questions, state["answers"], summary["wrong_question_ids"])
        self._apply_user_progress(session["user_id"], summary)
        if session["assignment_id"]:
            self.db.execute(
                """
                INSERT INTO assignment_submissions(assignment_id, user_id, result_id, submitted_at)
                VALUES (?, ?, ?, ?)
                """,
                (session["assignment_id"], session["user_id"], result_id, self.db.now()),
            )
        self.save_session_state(session_id, state, status="submitted")
        return self.get_result(result_id)

    def evaluate(self, questions: list[dict[str, Any]], answers: dict[str, dict[str, Any]]):
        score = 0.0
        correct = 0
        wrong = 0
        skipped = 0
        wrong_topics: list[str] = []
        wrong_question_ids: list[int] = []
        bookmarked_count = 0

        for question in questions:
            answer = answers.get(str(question["id"]), {})
            if answer.get("is_bookmarked"):
                bookmarked_count += 1
            if question.get("question_type") == "numerical":
                is_answered = bool(str(answer.get("numeric_answer", "")).strip())
                if not is_answered:
                    skipped += 1
                    continue
                is_correct = self._is_numerical_correct(question, answer)
            else:
                selected = answer.get("selected_option")
                if not selected:
                    skipped += 1
                    continue
                is_correct = selected == question["correct_option"]

            if is_correct:
                correct += 1
                score += float(question.get("marks") or 1)
            else:
                wrong += 1
                score -= float(question.get("negative_marks") or 0)
                wrong_topics.append(question["topic"])
                wrong_question_ids.append(question["id"])

        attempted = correct + wrong
        accuracy = (correct / attempted * 100.0) if attempted else 0.0
        duration_limit = sum(max(int(question.get("time_limit_sec") or 60), 15) for question in questions)
        return {
            "score": round(score, 2),
            "correct_count": correct,
            "wrong_count": wrong,
            "skipped_count": skipped,
            "attempted_count": attempted,
            "total_questions": len(questions),
            "accuracy": round(accuracy, 2),
            "wrong_topics": wrong_topics,
            "wrong_question_ids": wrong_question_ids,
            "bookmarked_count": bookmarked_count,
            "duration_sec": duration_limit,
        }

    def get_result(self, result_id: int) -> dict[str, Any]:
        row = self.db.fetchone("SELECT * FROM quiz_results WHERE id = ?", (result_id,))
        if not row:
            raise ValueError("Quiz result not found.")
        payload = dict(row)
        payload["wrong_topics"] = self.db.loads(payload.get("wrong_topics"), []) or []
        payload["wrong_question_ids"] = self.db.loads(payload.get("wrong_question_ids"), []) or []
        payload["answers"] = self.review_rows(result_id)
        return payload

    def results_for_user(self, user_id: int, limit: int = 10) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            "SELECT * FROM quiz_results WHERE user_id = ? ORDER BY attempted_at DESC LIMIT ?",
            (user_id, limit),
        )
        return [dict(row) for row in rows]

    def review_rows(self, result_id: int) -> list[dict[str, Any]]:
        rows = self.db.fetchall(
            """
            SELECT qa.*, q.question_text, q.explanation, q.topic, q.question_type,
                   q.option_a, q.option_b, q.option_c, q.option_d, q.correct_option,
                   q.numeric_answer AS expected_numeric_answer, q.answer_unit
            FROM quiz_answers qa
            JOIN questions q ON q.id = qa.question_id
            WHERE qa.result_id = ?
            ORDER BY qa.id
            """,
            (result_id,),
        )
        return [dict(row) for row in rows]

    def retry_wrong_question_ids(self, user_id: int, limit: int = 20) -> list[int]:
        rows = self.db.fetchall(
            """
            SELECT question_id
            FROM mistake_book
            WHERE user_id = ?
            ORDER BY wrong_count DESC, COALESCE(last_retry_at, last_wrong_at) DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        return [row["question_id"] for row in rows]

    def weak_topic_question_ids(self, user_id: int, limit: int = 25) -> list[int]:
        user_row = self.db.fetchone("SELECT weak_topics FROM users WHERE id = ?", (user_id,))
        weak_topics = self.db.loads(user_row["weak_topics"], []) if user_row else []
        if not weak_topics:
            rows = self.db.fetchall(
                """
                SELECT question_id
                FROM mistake_book
                WHERE user_id = ?
                ORDER BY wrong_count DESC
                LIMIT ?
                """,
                (user_id, limit),
            )
            return [row["question_id"] for row in rows]
        placeholders = ", ".join("?" for _ in weak_topics)
        params: list[Any] = [*weak_topics, limit]
        rows = self.db.fetchall(
            f"""
            SELECT id
            FROM questions
            WHERE status = 'approved' AND topic IN ({placeholders})
            ORDER BY RANDOM()
            LIMIT ?
            """,
            params,
        )
        return [row["id"] for row in rows]

    def _store_answer_review_rows(
        self,
        result_id: int,
        session_id: int,
        questions: list[dict[str, Any]],
        answers: dict[str, dict[str, Any]],
    ) -> None:
        rows = []
        for question in questions:
            answer = answers.get(str(question["id"]), {})
            is_correct = 0
            if question.get("question_type") == "numerical":
                if answer.get("numeric_answer"):
                    is_correct = int(self._is_numerical_correct(question, answer))
            else:
                is_correct = int(answer.get("selected_option") == question["correct_option"])
            rows.append(
                (
                    result_id,
                    session_id,
                    question["id"],
                    answer.get("selected_option"),
                    answer.get("numeric_answer"),
                    is_correct,
                    int(answer.get("is_bookmarked", False)),
                    int(answer.get("marked_for_review", False)),
                    int(answer.get("time_spent_sec", 0)),
                    self.db.now(),
                )
            )
        self.db.executemany(
            """
            INSERT INTO quiz_answers(
                result_id, session_id, question_id, selected_option, numeric_answer,
                is_correct, is_bookmarked, marked_for_review, time_spent_sec, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

    def _update_learning_records(
        self,
        user_id: int,
        questions: list[dict[str, Any]],
        answers: dict[str, dict[str, Any]],
        wrong_question_ids: list[int],
    ) -> None:
        now = self.db.now()
        wrong_set = set(wrong_question_ids)
        for question in questions:
            if question["id"] in wrong_set:
                existing = self.db.fetchone(
                    "SELECT id, wrong_count FROM mistake_book WHERE user_id = ? AND question_id = ?",
                    (user_id, question["id"]),
                )
                if existing:
                    self.db.execute(
                        """
                        UPDATE mistake_book
                        SET wrong_count = ?, last_wrong_at = ?
                        WHERE id = ?
                        """,
                        (existing["wrong_count"] + 1, now, existing["id"]),
                    )
                else:
                    self.db.execute(
                        """
                        INSERT INTO mistake_book(user_id, question_id, wrong_count, retry_count, last_wrong_at, notes)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (user_id, question["id"], 1, 0, now, question["topic"]),
                    )
                self._schedule_revision(user_id, question["id"])
            elif answers.get(str(question["id"])):
                self.db.execute(
                    """
                    UPDATE mistake_book
                    SET retry_count = retry_count + 1, last_retry_at = ?
                    WHERE user_id = ? AND question_id = ?
                    """,
                    (now, user_id, question["id"]),
                )

    def _schedule_revision(self, user_id: int, question_id: int) -> None:
        for stage_day in [1, 3, 7, 15, 30]:
            due_at = datetime.now(UTC).replace(microsecond=0).timestamp() + stage_day * 86400
            due_text = datetime.fromtimestamp(due_at, tz=UTC).replace(microsecond=0).isoformat()
            existing = self.db.fetchone(
                """
                SELECT id FROM revision_schedule
                WHERE user_id = ? AND question_id = ? AND stage_day = ? AND status = 'pending'
                """,
                (user_id, question_id, stage_day),
            )
            if existing:
                continue
            self.db.execute(
                """
                INSERT INTO revision_schedule(user_id, question_id, stage_day, due_at, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, question_id, stage_day, due_text, "pending", self.db.now()),
            )

    def _apply_user_progress(self, user_id: int, summary: dict[str, Any]) -> None:
        user_row = self.db.fetchone("SELECT total_score, xp, streak, last_active_at FROM users WHERE id = ?", (user_id,))
        if not user_row:
            return
        total_score = float(user_row["total_score"] or 0) + summary["score"]
        xp = int(user_row["xp"] or 0) + (summary["correct_count"] * 5)
        streak = self._next_streak(user_row["last_active_at"], int(user_row["streak"] or 0))
        weak_topics = self._top_topics(user_id)
        performance_trend = self._performance_trend(user_id, total_score)
        self.db.execute(
            """
            UPDATE users
            SET total_score = ?, xp = ?, streak = ?, last_active_at = ?,
                weak_topics = ?, performance_trend = ?
            WHERE id = ?
            """,
            (
                round(total_score, 2),
                xp,
                streak,
                self.db.now(),
                self.db.dumps(weak_topics),
                self.db.dumps(performance_trend),
                user_id,
            ),
        )

    def _top_topics(self, user_id: int) -> list[str]:
        rows = self.db.fetchall(
            """
            SELECT notes AS topic, wrong_count
            FROM mistake_book
            WHERE user_id = ?
            ORDER BY wrong_count DESC, last_wrong_at DESC
            LIMIT 5
            """,
            (user_id,),
        )
        return [row["topic"] for row in rows if row["topic"]]

    def _performance_trend(self, user_id: int, latest_total: float) -> list[float]:
        current = self.db.loads(
            self.db.fetchone("SELECT performance_trend FROM users WHERE id = ?", (user_id,))["performance_trend"],
            [],
        )
        trend = list(current or [])
        trend.append(round(latest_total, 2))
        return trend[-10:]

    def _user_batch_id(self, user_id: int) -> int | None:
        row = self.db.fetchone("SELECT batch_id FROM users WHERE id = ?", (user_id,))
        return row["batch_id"] if row else None

    @staticmethod
    def _next_streak(last_active_at: str | None, current_streak: int) -> int:
        if not last_active_at:
            return 1
        try:
            last_day = datetime.fromisoformat(last_active_at).date()
        except ValueError:
            return 1
        today = datetime.now(UTC).date()
        if last_day == today:
            return max(current_streak, 1)
        if (today - last_day).days == 1:
            return max(current_streak, 0) + 1
        return 1

    def _is_numerical_correct(self, question: dict[str, Any], answer: dict[str, Any]) -> bool:
        expected_unit = str(question.get("answer_unit", "")).strip().lower()
        if expected_unit and str(answer.get("unit_answer", "")).strip().lower() != expected_unit:
            return False
        try:
            expected = float(question.get("numeric_answer"))
            actual = float(answer.get("numeric_answer"))
        except (TypeError, ValueError):
            return False
        tolerance = float(question.get("tolerance") or 0)
        return abs(expected - actual) <= tolerance

    def _row_to_session(self, row) -> dict[str, Any]:
        payload = dict(row)
        payload["state"] = self.db.loads(payload["session_data"], {}) or {}
        payload["state"].setdefault("current_index", 0)
        payload["state"].setdefault("remaining_sec", payload.get("duration_limit_sec", 0))
        payload["state"].setdefault("answers", {})
        payload["state"].setdefault("visited", [int(payload["state"].get("current_index", 0) or 0)])
        return payload
