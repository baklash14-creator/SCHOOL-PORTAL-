"""PostgreSQL connection handling (psycopg2). Credentials come from the environment."""
from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import psycopg2
from psycopg2 import errors
from psycopg2.extras import RealDictCursor

ROOT = Path(__file__).resolve().parent.parent


class DatabaseError(Exception):
    """Friendly, user-displayable database problem."""


def load_env_file(path: Path = ROOT / ".env") -> None:
    """Tiny .env reader so no extra dependency is needed."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class DatabaseConfig:
    host: str = "localhost"
    port: int = 5432
    dbname: str = "school_portal"
    user: str = "postgres"
    password: str = ""

    @classmethod
    def from_env(cls) -> "DatabaseConfig":
        load_env_file()
        return cls(host=os.getenv("DB_HOST", "localhost"),
                   port=int(os.getenv("DB_PORT", "5432")),
                   dbname=os.getenv("DB_NAME", "school_portal"),
                   user=os.getenv("DB_USER", "postgres"),
                   password=os.getenv("DB_PASSWORD", ""))

    def as_kwargs(self) -> dict:
        return {"host": self.host, "port": self.port, "dbname": self.dbname,
                "user": self.user, "password": self.password, "connect_timeout": 5}


class Database:
    """Opens a short-lived connection per operation (simple and safe for a desktop app)."""

    def __init__(self, config: DatabaseConfig) -> None:
        self._config = config

    @contextmanager
    def cursor(self):
        conn = None
        try:
            conn = psycopg2.connect(**self._config.as_kwargs())
            with conn:  # commit on success, roll back on error
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    yield cur
        except errors.UniqueViolation as exc:
            raise DatabaseError("A record with the same unique values already exists "
                                "(for example the same email, student number or course code).") from exc
        except errors.ForeignKeyViolation as exc:
            raise DatabaseError("This record is linked to other records, so the change is "
                                "not allowed (remove the linked enrolments or courses first).") from exc
        except errors.RaiseException as exc:  # RAISE EXCEPTION from triggers / procedures
            raise DatabaseError(exc.diag.message_primary or str(exc)) from exc
        except errors.CheckViolation as exc:
            raise DatabaseError("The database rejected a value that breaks a rule.") from exc
        except psycopg2.OperationalError as exc:
            raise DatabaseError(f"Cannot connect to PostgreSQL: {str(exc).strip()}") from exc
        except psycopg2.Error as exc:
            raise DatabaseError(str(exc).strip()) from exc
        finally:
            if conn is not None:
                conn.close()

    def ping(self) -> None:
        with self.cursor() as cur:
            cur.execute("SELECT 1")

    def initialise(self, with_seed: bool = True) -> None:
        """Run every database/NN_*.sql file in order (skipping sample data if asked)."""
        files = sorted((ROOT / "database").glob("[0-9][0-9]_*.sql"))
        if not with_seed:
            files = [path for path in files if "seed" not in path.name]
        with self.cursor() as cur:
            for path in files:
                cur.execute(path.read_text(encoding="utf-8"))  # no params: '%' is safe

    def query(self, sql_text: str, params=None) -> list[dict]:
        """Run a SELECT / function call and return rows as dicts."""
        with self.cursor() as cur:
            cur.execute(sql_text, params)
            return [dict(row) for row in cur.fetchall()]

    def call(self, sql_text: str, params=None) -> None:
        """Run a statement that returns nothing, e.g. CALL sp_transfer_student(...)."""
        with self.cursor() as cur:
            cur.execute(sql_text, params)
