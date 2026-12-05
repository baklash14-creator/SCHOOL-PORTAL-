"""Repositories: the only place that talks SQL. Queries are always parameterised."""
from __future__ import annotations

from abc import ABC, abstractmethod

from psycopg2 import sql

from app.database import Database, DatabaseError
from app.models import (Assessment, Course, Department, Enrollment, Student, Teacher)


class BaseRepository(ABC):
    """Generic CRUD for any model exposing id, to_dict() and from_dict()."""

    table = ""

    def __init__(self, db: Database) -> None:
        self._db = db

    @abstractmethod
    def _build(self, row: dict):
        """Turn a database row into a domain object."""

    def get_all(self) -> list:
        query = sql.SQL("SELECT * FROM {} ORDER BY id").format(sql.Identifier(self.table))
        with self._db.cursor() as cur:
            cur.execute(query)
            return [self._build(dict(row)) for row in cur.fetchall()]

    def add(self, item) -> int:
        data = {k: v for k, v in item.to_dict().items() if v is not None}
        query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING id").format(
            sql.Identifier(self.table),
            sql.SQL(", ").join(map(sql.Identifier, data)),
            sql.SQL(", ").join(sql.Placeholder() * len(data)),
        )
        with self._db.cursor() as cur:
            cur.execute(query, list(data.values()))
            return cur.fetchone()["id"]

    def update(self, item) -> None:
        data = {k: v for k, v in item.to_dict().items() if k != "id" and v is not None}
        assignments = sql.SQL(", ").join(
            sql.SQL("{} = %s").format(sql.Identifier(column)) for column in data
        )
        query = sql.SQL("UPDATE {} SET {} WHERE id = %s").format(
            sql.Identifier(self.table), assignments
        )
        with self._db.cursor() as cur:
            cur.execute(query, [*data.values(), item.id])
            if cur.rowcount == 0:
                raise DatabaseError("That record no longer exists. Reload and try again.")

    def delete(self, item_id: int) -> None:
        query = sql.SQL("DELETE FROM {} WHERE id = %s").format(sql.Identifier(self.table))
        with self._db.cursor() as cur:
            cur.execute(query, [item_id])
            if cur.rowcount == 0:
                raise DatabaseError("That record no longer exists. Reload and try again.")


class DepartmentRepository(BaseRepository):
    table = "departments"

    def _build(self, row):
        return Department.from_dict(row)


class StudentRepository(BaseRepository):
    table = "students"

    def _build(self, row):
        return Student.from_dict(row)


class TeacherRepository(BaseRepository):
    table = "teachers"

    def _build(self, row):
        return Teacher.from_dict(row)


class CourseRepository(BaseRepository):
    table = "courses"

    def _build(self, row):
        return Course.from_dict(row)


class EnrollmentRepository(BaseRepository):
    table = "enrollments"

    def _build(self, row):
        return Enrollment.from_dict(row)


class AssessmentRepository(BaseRepository):
    table = "assessments"

    def _build(self, row):
        return Assessment.from_dict(row)


class ReportRepository:
    """Read-only reports (views and functions) plus calls to stored procedures."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def course_summary(self) -> list[dict]:
        return self._db.query("SELECT * FROM v_course_summary ORDER BY code")

    def transcript(self, student_id: int) -> list[dict]:
        return self._db.query("SELECT * FROM fn_get_transcript(%s)", [student_id])

    def gpa(self, student_id: int):
        return self._db.query("SELECT fn_student_gpa(%s) AS gpa", [student_id])[0]["gpa"]

    def transfer_student(self, student_id: int, from_course: int, to_course: int) -> None:
        """Atomic: the stored procedure drops the old enrolment and creates the new one,
        or does neither if the new course is full."""
        self._db.call("CALL sp_transfer_student(%s, %s, %s)", [student_id, from_course, to_course])

    def enroll_many(self, student_id: int, course_ids: list[int]) -> None:
        """Enrol a student in several courses in ONE transaction: if any course is full or
        invalid, none of the enrolments are saved."""
        with self._db.cursor() as cur:
            for course_id in course_ids:
                cur.execute("CALL sp_enroll_student(%s, %s)", [student_id, course_id])

    def record_scores(self, enrollment_id: int, scores: dict[str, float]) -> None:
        """Save a set of scores for one enrolment in ONE transaction (all or none)."""
        with self._db.cursor() as cur:
            for assessment_type, score in scores.items():
                cur.execute("CALL sp_record_score(%s, %s, %s)", [enrollment_id, assessment_type, score])
