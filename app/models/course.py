"""Course data model."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Course:
    id: int | None = None
    course_code: str = ""
    title: str = ""
    department: str = ""
    credits: int = 3

    @classmethod
    def from_row(cls, row: tuple) -> "Course":
        """Maps a database row tuple to a Course object."""
        return cls(
            id=row[0],
            course_code=row[1],
            title=row[2],
            department=row[3],
            credits=row[4] if len(row) > 4 else 3,
        )