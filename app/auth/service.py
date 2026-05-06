"""Authentication, account recovery, and remembered login management."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import string

from app.config import APP_VERSION, GUEST_PREFIX, REMEMBER_ME_KEY
from app.database.db import Database
from app.models.constants import SOFTWARE_VERSION_LABEL
from app.models.entities import User


class AuthService:
    def __init__(self, db: Database) -> None:
        self.db = db

    @staticmethod
    def hash_password(password: str) -> str:
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return f"{salt.hex()}:{digest.hex()}"

    @staticmethod
    def verify_password(password: str, stored_hash: str) -> bool:
        salt_hex, digest_hex = stored_hash.split(":")
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(expected, actual)

    def password_strength_feedback(self, password: str) -> tuple[bool, str]:
        if len(password) < 8:
            return False, "Password must be at least 8 characters."
        if not any(char.isupper() for char in password):
            return False, "Add at least one uppercase letter."
        if not any(char.islower() for char in password):
            return False, "Add at least one lowercase letter."
        if not any(char.isdigit() for char in password):
            return False, "Add at least one number."
        return True, "Strong password"

    def register(
        self,
        user_id: str,
        name: str,
        password: str,
        role: str = "student",
        security_question: str = "",
        security_answer: str = "",
        batch_id: int | None = None,
        department: str = "",
        remember_me: bool = False,
    ) -> User:
        user_id = user_id.strip()
        name = name.strip()
        if not user_id or not name:
            raise ValueError("User ID and full name are required.")
        existing = self.db.fetchone("SELECT id FROM users WHERE user_id = ?", (user_id,))
        if existing:
            raise ValueError("User ID already exists")

        is_strong, message = self.password_strength_feedback(password)
        if not is_strong:
            raise ValueError(message)

        recovery_code = self.generate_recovery_code()
        new_id = self.db.execute(
            """
            INSERT INTO users(
                user_id, name, password_hash, role, created_at,
                security_question, security_answer_hash, recovery_code_hash,
                batch_id, department, remember_me, avatar_color
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                name,
                self.hash_password(password),
                role,
                self.db.now(),
                security_question.strip(),
                self.hash_password(security_answer.strip()) if security_answer.strip() else "",
                self.hash_password(recovery_code),
                batch_id,
                department.strip(),
                int(remember_me),
                self._avatar_color_for_user(user_id),
            ),
        )
        if remember_me:
            self.remember_user(user_id)
        return self.get_user_by_id(new_id)

    def login(self, user_id: str, password: str, remember_me: bool = False, role: str | None = None) -> User:
        row = self.db.fetchone("SELECT * FROM users WHERE user_id = ?", (user_id.strip(),))
        if not row:
            raise ValueError("Invalid credentials")
        if role and row["role"] != role:
            raise ValueError("Selected role does not match this profile.")
        if not self.verify_password(password, row["password_hash"]):
            raise ValueError("Invalid credentials")
        self._touch_login(row["id"], remember_me)
        return self.get_user_by_id(row["id"])

    def create_guest_user(self) -> User:
        suffix = secrets.token_hex(2)
        guest_user_id = f"{GUEST_PREFIX}_{suffix}"
        guest_name = f"Guest {suffix.upper()}"
        new_id = self.db.execute(
            """
            INSERT INTO users(
                user_id, name, password_hash, role, created_at,
                guest, avatar_color
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                guest_user_id,
                guest_name,
                self.hash_password(secrets.token_urlsafe(12)),
                "guest",
                self.db.now(),
                1,
                "#64748B",
            ),
        )
        return self.get_user_by_id(new_id)

    def get_user_by_id(self, user_db_id: int) -> User:
        row = self.db.fetchone("SELECT * FROM users WHERE id = ?", (user_db_id,))
        if not row:
            raise ValueError("User not found")
        return self._row_to_user(row)

    def get_user_by_user_id(self, user_id: str) -> User | None:
        row = self.db.fetchone("SELECT * FROM users WHERE user_id = ?", (user_id.strip(),))
        return self._row_to_user(row) if row else None

    def remember_user(self, user_id: str) -> None:
        self.db.set_setting(REMEMBER_ME_KEY, user_id.strip())

    def clear_remembered_user(self) -> None:
        self.db.set_setting(REMEMBER_ME_KEY, "")

    def get_remembered_user(self) -> User | None:
        remembered = self.db.get_setting(REMEMBER_ME_KEY, "")
        if not remembered:
            return None
        return self.get_user_by_user_id(str(remembered))

    def get_security_question(self, user_id: str) -> str:
        row = self.db.fetchone("SELECT security_question FROM users WHERE user_id = ?", (user_id.strip(),))
        if not row:
            raise ValueError("User ID not found.")
        if not row["security_question"]:
            raise ValueError("Security question is not configured for this user.")
        return row["security_question"]

    def reset_password_with_security_answer(
        self,
        user_id: str,
        security_answer: str,
        new_password: str,
    ) -> None:
        row = self.db.fetchone(
            "SELECT id, security_answer_hash FROM users WHERE user_id = ?",
            (user_id.strip(),),
        )
        if not row or not row["security_answer_hash"]:
            raise ValueError("Security answer reset is not available.")
        if not self.verify_password(security_answer.strip(), row["security_answer_hash"]):
            raise ValueError("Security answer does not match.")
        self._set_new_password(row["id"], new_password)

    def generate_recovery_code(self) -> str:
        alphabet = string.ascii_uppercase + string.digits
        return "".join(secrets.choice(alphabet) for _ in range(8))

    def issue_recovery_code(self, user_id: str) -> str:
        row = self.db.fetchone("SELECT id FROM users WHERE user_id = ?", (user_id.strip(),))
        if not row:
            raise ValueError("User ID not found.")
        code = self.generate_recovery_code()
        self.db.execute(
            "UPDATE users SET recovery_code_hash = ? WHERE id = ?",
            (self.hash_password(code), row["id"]),
        )
        return code

    def reset_password_with_recovery_code(self, user_id: str, recovery_code: str, new_password: str) -> None:
        row = self.db.fetchone(
            "SELECT id, recovery_code_hash FROM users WHERE user_id = ?",
            (user_id.strip(),),
        )
        if not row or not row["recovery_code_hash"]:
            raise ValueError("Recovery code reset is not available.")
        if not self.verify_password(recovery_code.strip(), row["recovery_code_hash"]):
            raise ValueError("Recovery code is invalid.")
        self._set_new_password(row["id"], new_password)

    def admin_reset_password(
        self,
        admin_user_id: str,
        admin_password: str,
        target_user_id: str,
        new_password: str,
    ) -> None:
        admin_row = self.db.fetchone("SELECT * FROM users WHERE user_id = ?", (admin_user_id.strip(),))
        if not admin_row or admin_row["role"] != "admin":
            raise ValueError("Admin profile not found.")
        if not self.verify_password(admin_password, admin_row["password_hash"]):
            raise ValueError("Admin credentials are invalid.")
        row = self.db.fetchone("SELECT id FROM users WHERE user_id = ?", (target_user_id.strip(),))
        if not row:
            raise ValueError("User ID not found.")
        self._set_new_password(row["id"], new_password)

    def profile_counts(self) -> dict[str, object]:
        total_users_row = self.db.fetchone("SELECT COUNT(*) AS count FROM users WHERE guest = 0")
        active_today_row = self.db.fetchone(
            "SELECT COUNT(*) AS count FROM users WHERE date(COALESCE(last_active_at, created_at)) = date('now')"
        )
        top_score_row = self.db.fetchone("SELECT MAX(total_score) AS score FROM users")
        return {
            "total_users": total_users_row["count"] if total_users_row else 0,
            "today_active_users": active_today_row["count"] if active_today_row else 0,
            "top_score": round(top_score_row["score"] or 0, 2) if top_score_row else 0,
            "software_version": SOFTWARE_VERSION_LABEL,
        }

    def returning_greeting(self) -> str:
        user = self.get_remembered_user()
        if user:
            return f"Welcome back, {user.name}"
        latest = self.db.fetchone(
            "SELECT name FROM users WHERE guest = 0 ORDER BY COALESCE(last_login_at, created_at) DESC LIMIT 1"
        )
        if latest:
            return f"Good to see learners returning, last active: {latest['name']}"
        return "Welcome to your mining exam prep cockpit"

    def _set_new_password(self, user_id: int, new_password: str) -> None:
        is_strong, message = self.password_strength_feedback(new_password)
        if not is_strong:
            raise ValueError(message)
        self.db.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (self.hash_password(new_password), user_id),
        )

    def _touch_login(self, user_id: int, remember_me: bool) -> None:
        user = self.get_user_by_id(user_id)
        if remember_me:
            self.remember_user(user.user_id)
        else:
            self.clear_remembered_user()
        self.db.execute(
            """
            UPDATE users
            SET remember_me = ?, last_login_at = ?, last_active_at = ?
            WHERE id = ?
            """,
            (int(remember_me), self.db.now(), self.db.now(), user_id),
        )

    @staticmethod
    def _avatar_color_for_user(user_id: str) -> str:
        palette = ["#2563EB", "#7C3AED", "#10B981", "#F59E0B", "#EC4899"]
        return palette[sum(ord(ch) for ch in user_id) % len(palette)]

    @staticmethod
    def _row_to_user(row) -> User:
        return User(
            id=row["id"],
            user_id=row["user_id"],
            name=row["name"],
            role=row["role"],
            total_score=row["total_score"],
            xp=row["xp"] or 0,
            streak=row["streak"] or 0,
            daily_goal=row["daily_goal"] or 20,
            batch_id=row["batch_id"],
            department=row["department"] or "",
            guest=bool(row["guest"]),
            avatar_color=row["avatar_color"] or "#2563EB",
        )
