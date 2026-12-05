"""Run database/tests/db_tests.sql and save the results to database/tests/test_results.txt.

    python scripts/run_db_tests.py
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import psycopg2  # noqa: E402
from psycopg2.extras import RealDictCursor  # noqa: E402

from app.database import DatabaseConfig  # noqa: E402


def main() -> int:
    text = (ROOT / "database" / "tests" / "db_tests.sql").read_text(encoding="utf-8")
    head, rest = text.split("-- @@RESULTS@@")
    select_sql, tail = rest.split("-- @@END@@")

    conn = psycopg2.connect(**DatabaseConfig.from_env().as_kwargs())
    conn.autocommit = True  # the script manages its own BEGIN ... ROLLBACK
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(head)
            cur.execute(select_sql)
            rows = cur.fetchall()
            cur.execute(tail)
    finally:
        conn.close()

    passed = sum(1 for row in rows if row["result"] == "PASS")
    lines = [f"Database test results - {datetime.now():%Y-%m-%d %H:%M}", ""]
    lines += [f"{row['result']}  {row['name']}" for row in rows]
    lines += ["", f"{passed} of {len(rows)} tests passed."]
    report = "\n".join(lines)
    print(report)
    (ROOT / "database" / "tests" / "test_results.txt").write_text(report + "\n", encoding="utf-8")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
