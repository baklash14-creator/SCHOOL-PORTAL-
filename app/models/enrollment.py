"""Enrollment data model linking students and courses."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Enrollment:
    id: int | None = None
    student_id: int | None = None
    course_id: int | None = None
    semester: str = ""
    grade: str | None = None

    @classmethod
    def from_row(cls, row: tuple) -> "Enrollment":
        """Maps a database row tuple to an Enrollment object."""
        return cls(
            id=row[0],
            student_id=row[1],
            course_id=row[2],
            semester=row[3] if len(row) > 3 else "",
            grade=row[4] if len(row) > 4 else None,
        )