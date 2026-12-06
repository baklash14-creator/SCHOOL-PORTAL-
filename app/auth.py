"""OOP Authentication & Role-Based Access Control (Admin, Teacher, Student)."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Optional

from app.activity import ActivityLog
from app.database import Database, DatabaseError

_SALT = "school_portal_dpg_2026_"


def hash_password(plain: str) -> str:
    return hashlib.sha256(f"{_SALT}{plain}".encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class UserSession:
    user_id: int
    username: str
    role: str  # "Admin" | "Teacher" | "Student"
    display_name: str
    student_id: Optional[int] = None
    teacher_id: Optional[int] = None

    @property
    def is_admin(self) -> bool:
        return self.role == "Admin"

    @property
    def is_teacher(self) -> bool:
        return self.role == "Teacher"

    @property
    def is_student(self) -> bool:
        return self.role == "Student"


class AuthService:
    """Authenticates portal users against PostgreSQL (with automatic demo-seed fallback if 09_auth.sql wasn't run yet)."""

    def __init__(self, db: Database) -> None:
        self._db = db
        self.activity = ActivityLog(db)  # login history (sign-ins and failed attempts)

    def ensure_auth_table(self) -> None:
        """Auto-migrates portal_users if the user forgot to run 09_auth.sql manually."""
        sql_path = __import__("pathlib").Path(__file__).resolve().parent.parent / "database" / "09_auth.sql"
        if sql_path.is_file():
            self._db.call(sql_path.read_text(encoding="utf-8"))

    def authenticate(self, username: str, password: str, expected_role: Optional[str] = None) -> UserSession:
        """Check the credentials and write the attempt (success or failure) to the login history."""
        clean = (username or "").strip()
        try:
            session = self._authenticate_core(username, password, expected_role)
        except ValueError as exc:
            if clean and password:
                self.activity.record_login(clean, expected_role, False, str(exc))
            raise
        self.activity.record_login(session.username, session.role, True, "Signed in")
        return session

    def _authenticate_core(self, username: str, password: str, expected_role: Optional[str] = None) -> UserSession:
        clean_user = (username or "").strip()
        if not clean_user or not password:
            raise ValueError("Please enter both username and password.")

        pw_hash = hash_password(password)
        try:
            rows = self._db.query(
                """
                SELECT u.id, u.username, u.role, u.student_id, u.teacher_id,
                       s.first_name AS s_fn, s.last_name AS s_ln, s.student_number,
                       t.title AS t_title, t.first_name AS t_fn, t.last_name AS t_ln
                FROM portal_users u
                LEFT JOIN students s ON s.id = u.student_id
                LEFT JOIN teachers t ON t.id = u.teacher_id
                WHERE lower(u.username) = lower(%s) AND u.password_hash = %s
                """,
                [clean_user, pw_hash],
            )
        except DatabaseError as exc:
            if "portal_users" in str(exc):
                self.ensure_auth_table()
                return self._authenticate_core(username, password, expected_role)
            raise

        # Also allow students to log in with their email address if they used student_number in portal_users
        if not rows:
            rows = self._db.query(
                """
                SELECT u.id, u.username, u.role, u.student_id, u.teacher_id,
                       s.first_name AS s_fn, s.last_name AS s_ln, s.student_number,
                       NULL AS t_title, NULL AS t_fn, NULL AS t_ln
                FROM portal_users u
                JOIN students s ON s.id = u.student_id
                WHERE lower(s.email) = lower(%s) AND u.password_hash = %s
                """,
                [clean_user, pw_hash],
            )

        if not rows:
            raise ValueError("Invalid username or password.")

        row = rows[0]
        if expected_role and row["role"] != expected_role:
            raise ValueError(f"This account is registered as '{row['role']}', not '{expected_role}'.")

        if row["role"] == "Admin":
            disp = "System Administrator"
        elif row["role"] == "Teacher":
            disp = f"{row['t_title']} {row['t_fn']} {row['t_ln']}"
        else:
            disp = f"{row['s_fn']} {row['s_ln']} ({row['student_number']})"

        return UserSession(
            user_id=row["id"],
            username=row["username"],
            role=row["role"],
            display_name=disp,
            student_id=row["student_id"],
            teacher_id=row["teacher_id"],
        )

    def register_account(self, username: str, plain_password: str, role: str,
                         student_id: Optional[int] = None, teacher_id: Optional[int] = None) -> None:
        pw_hash = hash_password(plain_password)
        self._db.call(
            """
            INSERT INTO portal_users (username, password_hash, role, student_id, teacher_id)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (username) DO NOTHING
            """,
            [username.strip(), pw_hash, role, student_id, teacher_id],
        )
