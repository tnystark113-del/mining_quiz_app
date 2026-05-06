"""SQLite database setup, migrations, and repository helpers."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable

from app import get_logger, log_major_error
from app.config import DB_PATH
from app.models.constants import MINING_KNOWLEDGE_BASE, SOFTWARE_VERSION_LABEL


class Database:
    """Low-level database wrapper for schema initialization and CRUD operations."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self.logger = get_logger(__name__)

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        with self.connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS batches (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    batch_type TEXT NOT NULL DEFAULT 'Class',
                    department TEXT DEFAULT '',
                    description TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'student',
                    profile_photo TEXT,
                    total_score REAL DEFAULT 0,
                    subject_points TEXT DEFAULT '{}',
                    rank INTEGER DEFAULT 0,
                    badges TEXT DEFAULT '[]',
                    achievements TEXT DEFAULT '[]',
                    bookmarked_questions TEXT DEFAULT '[]',
                    weak_topics TEXT DEFAULT '[]',
                    performance_trend TEXT DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    security_question TEXT DEFAULT '',
                    security_answer_hash TEXT DEFAULT '',
                    recovery_code_hash TEXT DEFAULT '',
                    remember_me INTEGER DEFAULT 0,
                    last_login_at TEXT,
                    last_active_at TEXT,
                    xp INTEGER DEFAULT 0,
                    streak INTEGER DEFAULT 0,
                    daily_goal INTEGER DEFAULT 20,
                    guest INTEGER DEFAULT 0,
                    batch_id INTEGER,
                    department TEXT DEFAULT '',
                    avatar_color TEXT DEFAULT '#2563EB',
                    FOREIGN KEY (batch_id) REFERENCES batches(id)
                );

                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    difficulty TEXT NOT NULL,
                    question_text TEXT NOT NULL,
                    option_a TEXT NOT NULL,
                    option_b TEXT NOT NULL,
                    option_c TEXT NOT NULL,
                    option_d TEXT NOT NULL,
                    correct_option TEXT NOT NULL,
                    explanation TEXT,
                    marks REAL DEFAULT 1,
                    negative_marks REAL DEFAULT 0.25,
                    time_limit_sec INTEGER DEFAULT 60,
                    image_path TEXT,
                    tags TEXT DEFAULT '[]',
                    question_type TEXT DEFAULT 'mcq',
                    status TEXT DEFAULT 'approved',
                    created_by INTEGER,
                    approved_by INTEGER,
                    created_at TEXT NOT NULL,
                    scenario_text TEXT DEFAULT '',
                    formula_text TEXT DEFAULT '',
                    numeric_answer TEXT DEFAULT '',
                    answer_unit TEXT DEFAULT '',
                    tolerance REAL DEFAULT 0,
                    concept_notes TEXT DEFAULT '',
                    common_mistakes TEXT DEFAULT '',
                    shortcut_notes TEXT DEFAULT '',
                    law_reference TEXT DEFAULT '',
                    FOREIGN KEY (created_by) REFERENCES users(id),
                    FOREIGN KEY (approved_by) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS quiz_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    quiz_type TEXT NOT NULL,
                    subject TEXT,
                    topic TEXT,
                    assignment_id INTEGER,
                    total_questions INTEGER NOT NULL,
                    duration_limit_sec INTEGER NOT NULL,
                    session_data TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'in_progress',
                    started_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS quiz_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER,
                    user_id INTEGER NOT NULL,
                    quiz_type TEXT NOT NULL,
                    subject TEXT,
                    topic TEXT,
                    score REAL NOT NULL,
                    correct_count INTEGER NOT NULL,
                    wrong_count INTEGER NOT NULL,
                    skipped_count INTEGER NOT NULL DEFAULT 0,
                    total_questions INTEGER NOT NULL DEFAULT 0,
                    accuracy REAL NOT NULL,
                    speed_qpm REAL DEFAULT 0,
                    duration_sec INTEGER NOT NULL,
                    rank_at_time INTEGER DEFAULT 0,
                    wrong_topics TEXT DEFAULT '[]',
                    wrong_question_ids TEXT DEFAULT '[]',
                    bookmarked_count INTEGER DEFAULT 0,
                    attempted_at TEXT NOT NULL,
                    assignment_id INTEGER,
                    batch_id INTEGER,
                    FOREIGN KEY (session_id) REFERENCES quiz_sessions(id),
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (batch_id) REFERENCES batches(id)
                );

                CREATE TABLE IF NOT EXISTS quiz_answers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    result_id INTEGER,
                    session_id INTEGER,
                    question_id INTEGER NOT NULL,
                    selected_option TEXT,
                    numeric_answer TEXT,
                    is_correct INTEGER NOT NULL DEFAULT 0,
                    is_bookmarked INTEGER NOT NULL DEFAULT 0,
                    marked_for_review INTEGER NOT NULL DEFAULT 0,
                    time_spent_sec INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (result_id) REFERENCES quiz_results(id),
                    FOREIGN KEY (session_id) REFERENCES quiz_sessions(id),
                    FOREIGN KEY (question_id) REFERENCES questions(id)
                );

                CREATE TABLE IF NOT EXISTS leaderboard (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    period TEXT NOT NULL,
                    subject TEXT,
                    batch_id INTEGER,
                    points REAL NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (batch_id) REFERENCES batches(id)
                );

                CREATE TABLE IF NOT EXISTS badges (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT UNIQUE NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    xp_value INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS bookmarked_questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    question_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE (user_id, question_id),
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (question_id) REFERENCES questions(id)
                );

                CREATE TABLE IF NOT EXISTS analytics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    metric_name TEXT NOT NULL,
                    metric_value TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS admin_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    admin_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    payload TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (admin_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    category TEXT NOT NULL,
                    is_read INTEGER DEFAULT 0,
                    trigger_at TEXT,
                    action_url TEXT DEFAULT '',
                    priority TEXT DEFAULT 'normal',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS mistake_book (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    question_id INTEGER NOT NULL,
                    wrong_count INTEGER NOT NULL DEFAULT 1,
                    retry_count INTEGER NOT NULL DEFAULT 0,
                    last_wrong_at TEXT NOT NULL,
                    last_retry_at TEXT,
                    notes TEXT DEFAULT '',
                    UNIQUE (user_id, question_id),
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (question_id) REFERENCES questions(id)
                );

                CREATE TABLE IF NOT EXISTS revision_schedule (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    question_id INTEGER NOT NULL,
                    stage_day INTEGER NOT NULL,
                    due_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    last_completed_at TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (question_id) REFERENCES questions(id)
                );

                CREATE TABLE IF NOT EXISTS concept_cards (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    title TEXT NOT NULL,
                    theory TEXT NOT NULL,
                    formulas TEXT DEFAULT '[]',
                    definitions TEXT DEFAULT '[]',
                    shortcuts TEXT DEFAULT '[]',
                    common_mistakes TEXT DEFAULT '[]',
                    law_reference TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS assignments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    batch_id INTEGER,
                    created_by INTEGER NOT NULL,
                    subject TEXT,
                    topic TEXT,
                    quiz_type TEXT NOT NULL,
                    question_limit INTEGER NOT NULL,
                    question_ids TEXT DEFAULT '[]',
                    due_at TEXT,
                    instructions TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'draft',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (batch_id) REFERENCES batches(id),
                    FOREIGN KEY (created_by) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS assignment_submissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    assignment_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    result_id INTEGER NOT NULL,
                    submitted_at TEXT NOT NULL,
                    FOREIGN KEY (assignment_id) REFERENCES assignments(id),
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (result_id) REFERENCES quiz_results(id)
                );

                CREATE TABLE IF NOT EXISTS certificates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                );

                CREATE TABLE IF NOT EXISTS update_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    version TEXT NOT NULL,
                    source TEXT NOT NULL,
                    notes TEXT DEFAULT '',
                    applied_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS lan_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_name TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    received_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_questions_status ON questions(status);
                CREATE INDEX IF NOT EXISTS idx_questions_subject ON questions(subject);
                CREATE INDEX IF NOT EXISTS idx_questions_topic ON questions(topic);
                CREATE INDEX IF NOT EXISTS idx_questions_difficulty ON questions(difficulty);
                CREATE INDEX IF NOT EXISTS idx_questions_created_by ON questions(created_by);
                CREATE INDEX IF NOT EXISTS idx_questions_status_subject_topic ON questions(status, subject, topic);
                CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON notifications(user_id, is_read, created_at);
                CREATE INDEX IF NOT EXISTS idx_admin_logs_created_at ON admin_logs(created_at);
                CREATE INDEX IF NOT EXISTS idx_quiz_sessions_user_status ON quiz_sessions(user_id, status, updated_at);
                """
            )
            self._migrate_columns(conn)

        self._seed_default_settings()
        self._seed_concept_cards()

    def _migrate_columns(self, conn: sqlite3.Connection) -> None:
        column_map = {
            "users": {
                "security_question": "TEXT DEFAULT ''",
                "security_answer_hash": "TEXT DEFAULT ''",
                "recovery_code_hash": "TEXT DEFAULT ''",
                "remember_me": "INTEGER DEFAULT 0",
                "last_login_at": "TEXT",
                "last_active_at": "TEXT",
                "xp": "INTEGER DEFAULT 0",
                "streak": "INTEGER DEFAULT 0",
                "daily_goal": "INTEGER DEFAULT 20",
                "guest": "INTEGER DEFAULT 0",
                "batch_id": "INTEGER",
                "department": "TEXT DEFAULT ''",
                "avatar_color": "TEXT DEFAULT '#2563EB'",
            },
            "questions": {
                "scenario_text": "TEXT DEFAULT ''",
                "formula_text": "TEXT DEFAULT ''",
                "numeric_answer": "TEXT DEFAULT ''",
                "answer_unit": "TEXT DEFAULT ''",
                "tolerance": "REAL DEFAULT 0",
                "concept_notes": "TEXT DEFAULT ''",
                "common_mistakes": "TEXT DEFAULT ''",
                "shortcut_notes": "TEXT DEFAULT ''",
                "law_reference": "TEXT DEFAULT ''",
            },
            "quiz_results": {
                "session_id": "INTEGER",
                "topic": "TEXT",
                "skipped_count": "INTEGER DEFAULT 0",
                "total_questions": "INTEGER DEFAULT 0",
                "wrong_question_ids": "TEXT DEFAULT '[]'",
                "bookmarked_count": "INTEGER DEFAULT 0",
                "assignment_id": "INTEGER",
                "batch_id": "INTEGER",
            },
            "leaderboard": {
                "batch_id": "INTEGER",
            },
            "notifications": {
                "action_url": "TEXT DEFAULT ''",
                "priority": "TEXT DEFAULT 'normal'",
            },
        }
        for table_name, columns in column_map.items():
            existing = self.table_columns(table_name, conn=conn)
            for column_name, definition in columns.items():
                if column_name not in existing:
                    conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")

    def execute(self, query: str, params: Iterable[Any] = ()) -> int:
        try:
            with self.connection() as conn:
                cur = conn.execute(query, tuple(params))
                return cur.lastrowid
        except sqlite3.Error as exc:
            log_major_error(__name__, "execute", "Database write failed.", exc, "DB-EXEC")
            raise

    def executemany(self, query: str, rows: Iterable[Iterable[Any]]) -> None:
        try:
            with self.connection() as conn:
                conn.executemany(query, list(rows))
        except sqlite3.Error as exc:
            log_major_error(__name__, "executemany", "Database bulk write failed.", exc, "DB-BULK")
            raise

    def fetchone(self, query: str, params: Iterable[Any] = ()) -> sqlite3.Row | None:
        try:
            with self.connection() as conn:
                return conn.execute(query, tuple(params)).fetchone()
        except sqlite3.Error as exc:
            log_major_error(__name__, "fetchone", "Database read failed.", exc, "DB-READ")
            raise

    def fetchall(self, query: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        try:
            with self.connection() as conn:
                return conn.execute(query, tuple(params)).fetchall()
        except sqlite3.Error as exc:
            log_major_error(__name__, "fetchall", "Database read failed.", exc, "DB-READ")
            raise

    def table_columns(self, table_name: str, conn: sqlite3.Connection | None = None) -> set[str]:
        if conn is None:
            with self.connection() as owned_conn:
                rows = owned_conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        else:
            rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        return {row["name"] for row in rows}

    def get_setting(self, key: str, default: Any = None) -> Any:
        row = self.fetchone("SELECT value FROM app_settings WHERE key = ?", (key,))
        if not row:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return row["value"]

    def set_setting(self, key: str, value: Any) -> None:
        payload = self.dumps(value)
        try:
            with self.connection() as conn:
                conn.execute(
                    """
                    INSERT INTO app_settings(key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (key, payload, self.now()),
                )
        except sqlite3.Error as exc:
            log_major_error(__name__, "set_setting", f"Unable to persist setting '{key}'.", exc, "DB-SETTING")
            raise

    def integrity_check(self) -> bool:
        row = self.fetchone("PRAGMA integrity_check")
        return bool(row and str(row[0]).lower() == "ok")

    def _seed_default_settings(self) -> None:
        if self.get_setting("app_version") is None:
            self.set_setting("app_version", SOFTWARE_VERSION_LABEL)
        if self.get_setting("preferred_theme") is None:
            self.set_setting("preferred_theme", "dark")
        if self.get_setting("remembered_user_id") is None:
            self.set_setting("remembered_user_id", "")
        if self.get_setting("update_manifest_source") is None:
            self.set_setting("update_manifest_source", "")

    def _seed_concept_cards(self) -> None:
        existing = self.fetchone("SELECT COUNT(*) AS count FROM concept_cards")
        if existing and existing["count"] > 0:
            return
        with self.connection() as conn:
            for topic, content in MINING_KNOWLEDGE_BASE.items():
                conn.execute(
                    """
                    INSERT INTO concept_cards(
                        subject, topic, title, theory, formulas, definitions,
                        shortcuts, common_mistakes, law_reference, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "Mining Engineering",
                        topic,
                        content["title"],
                        content["theory"],
                        self.dumps(content["formulas"]),
                        self.dumps(content["definitions"]),
                        self.dumps(content["shortcuts"]),
                        self.dumps(content["common_mistakes"]),
                        content["law_reference"],
                        self.now(),
                    ),
                )

    @staticmethod
    def dumps(value: Any) -> str:
        return json.dumps(value)

    @staticmethod
    def loads(value: str | None, default: Any = None) -> Any:
        if value in (None, ""):
            return default
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return default

    @staticmethod
    def now() -> str:
        return datetime.now(UTC).replace(microsecond=0).isoformat()
