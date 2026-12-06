from __future__ import annotations

import socket


class ActivityLog:
    """Sign-in history (login_history) and user actions (activity_log)."""

    def __init__(self, db) -> None:
        self.db = db

    def record_login(self, username, role, success, message="") -> None:
        try:
            self.db.call(
                "INSERT INTO login_history (username, role, success, detail, machine) "
                "VALUES (%s, %s, %s, %s, %s)",
                (username, role, bool(success), message or "", socket.gethostname()),
            )
        except Exception:
            pass  # logging must never block a login

    def record(self, username, role, action, detail="") -> None:
        try:
            self.db.call(
                "INSERT INTO activity_log (username, role, action, detail) "
                "VALUES (%s, %s, %s, %s)",
                (username, role, action, detail or ""),
            )
        except Exception:
            pass  # logging must never block an edit

    def logins(self, limit=500) -> list:
        return self.db.query(
            "SELECT logged_at, username, role, success, detail, machine "
            "FROM login_history ORDER BY logged_at DESC LIMIT %s",
            (limit,),
        )

    def actions(self, limit=500) -> list:
        return self.db.query(
            "SELECT created_at, username, role, action, detail "
            "FROM activity_log ORDER BY created_at DESC LIMIT %s",
            (limit,),
        )
