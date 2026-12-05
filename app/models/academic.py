"""Academic side of the portal: departments, courses (abstract + subclasses),
enrollments and assessment scores."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from .base import ValidationError, clean_text, not_in_future, to_date, to_float, to_int

# Tuples: immutable reference data. They mirror the rows seeded in
# database/02_reference_data.sql (assessment_weights table).
ASSESSMENT_TYPES = ("Quiz", "Assignment", "Midterm", "Exam", "Practical", "Project")
ENROLLMENT_STATUSES = ("Enrolled", "Completed", "Dropped")
THEORY_WEIGHTS = (("Quiz", 10), ("Assignment", 20), ("Midterm", 20), ("Exam", 50))
PRACTICAL_WEIGHTS = (("Assignment", 20), ("Practical", 50), ("Exam", 30))
CAPSTONE_WEIGHTS = (("Assignment", 10), ("Practical", 20), ("Project", 40), ("Exam", 30))


def _optional_id(value, field: str):
    return None if value in (None, "") else to_int(value, field)


class Department:
    def __init__(self, name, department_id=None):
        self.id = department_id
        self.name = name

    @property
    def id(self):
        return self.__id

    @id.setter
    def id(self, value) -> None:
        self.__id = None if value is None else to_int(value, "ID")

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value) -> None:
        self._name = clean_text(value, "Department name", max_len=80)

    def to_dict(self) -> dict:
        return {"name": self.name}

    @classmethod
    def from_dict(cls, data: dict) -> "Department":
        return cls(data.get("name"), data.get("id"))

    def __str__(self) -> str:
        return f"Department: {self.name}"


class Course(ABC):
    """Abstract course. Subclasses register themselves by `type_key` (factory below)."""

    type_key = ""
    type_label = ""
    _types: dict[str, type["Course"]] = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if cls.type_key:
            Course._types[cls.type_key] = cls

    def __init__(self, code, title, credit_hours, capacity, department_id,
                 teacher_id=None, course_id=None):
        self.id = course_id
        self.code = code
        self.title = title
        self.credit_hours = credit_hours
        self.capacity = capacity
        self.department_id = department_id
        self.teacher_id = teacher_id

    # ---- encapsulated attributes ---------------------------------------------
    @property
    def id(self):
        return self.__id

    @id.setter
    def id(self, value) -> None:
        self.__id = None if value is None else to_int(value, "ID")

    @property
    def code(self) -> str:
        return self._code

    @code.setter
    def code(self, value) -> None:
        text = clean_text(value, "Course code", max_len=12).upper()
        if not (2 <= len(text) - 3 <= 4 and text[:-3].isalpha() and text[-3:].isdigit()):
            raise ValidationError("Course code must be 2-4 letters then 3 digits, e.g. CS101.")
        self._code = text

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, value) -> None:
        self._title = clean_text(value, "Course title")

    @property
    def credit_hours(self) -> int:
        return self._credit_hours

    @credit_hours.setter
    def credit_hours(self, value) -> None:
        self._credit_hours = to_int(value, "Credit hours", minimum=1, maximum=8)

    @property
    def capacity(self) -> int:
        return self._capacity

    @capacity.setter
    def capacity(self, value) -> None:
        self._capacity = to_int(value, "Capacity", minimum=1, maximum=500)

    @property
    def department_id(self) -> int:
        return self._department_id

    @department_id.setter
    def department_id(self, value) -> None:
        self._department_id = to_int(value, "Department")

    @property
    def teacher_id(self):
        return self._teacher_id

    @teacher_id.setter
    def teacher_id(self, value) -> None:
        self._teacher_id = _optional_id(value, "Teacher")

    # ---- static helpers (mirror the SQL functions fn_letter_grade / fn_grade_points)
    @staticmethod
    def letter_grade(mark):
        if mark is None:
            return None
        for limit, letter in ((80, "A"), (70, "B"), (60, "C"), (50, "D")):
            if mark >= limit:
                return letter
        return "F"

    @staticmethod
    def grade_points(mark):
        letter = Course.letter_grade(mark)
        return None if letter is None else {"A": 4, "B": 3, "C": 2, "D": 1, "F": 0}[letter]

    # ---- polymorphic behaviour -----------------------------------------------
    @abstractmethod
    def assessment_weights(self) -> tuple:
        """((assessment type, weight), ...) summing to 100; differs per course type."""

    def final_mark(self, scores: dict):
        """Weighted average of the scores recorded so far (same rule as fn_final_mark)."""
        weights = dict(self.assessment_weights())
        used = {kind: score for kind, score in scores.items() if kind in weights}
        if not used:
            return None
        total = sum(weights[kind] for kind in used)
        return round(sum(score * weights[kind] for kind, score in used.items()) / total, 2)

    def has_seats(self, enrolled: int) -> bool:
        return enrolled < self.capacity

    def describe(self) -> str:
        return f"{self.code} {self.title} ({self.type_label}, {self.credit_hours} credits)"

    # ---- factory + persistence helpers ---------------------------------------
    @classmethod
    def type_options(cls) -> tuple:
        return tuple((key, klass.type_label) for key, klass in Course._types.items())

    @classmethod
    def create(cls, type_key: str, **kwargs) -> "Course":
        try:
            klass = Course._types[type_key]
        except KeyError as exc:
            raise ValidationError(f"Unknown course type: {type_key!r}.") from exc
        return klass(**kwargs)

    def to_dict(self) -> dict:
        return {"code": self.code, "title": self.title, "course_type": self.type_key,
                "credit_hours": self.credit_hours, "capacity": self.capacity,
                "department_id": self.department_id, "teacher_id": self.teacher_id}

    @classmethod
    def from_dict(cls, data: dict) -> "Course":
        return cls.create(data.get("course_type"), code=data.get("code"), title=data.get("title"),
                          credit_hours=data.get("credit_hours"), capacity=data.get("capacity"),
                          department_id=data.get("department_id"),
                          teacher_id=data.get("teacher_id"), course_id=data.get("id"))

    def __str__(self) -> str:
        return self.describe()

    def __repr__(self) -> str:
        return f"<{type(self).__name__} id={self.id} {self.code}>"


class TheoryCourse(Course):
    type_key = "theory"
    type_label = "Theory"

    def assessment_weights(self) -> tuple:
        return THEORY_WEIGHTS


class PracticalCourse(Course):
    type_key = "practical"
    type_label = "Practical"

    def assessment_weights(self) -> tuple:
        return PRACTICAL_WEIGHTS


class CapstoneCourse(PracticalCourse):
    """Multilevel inheritance: Course -> PracticalCourse -> CapstoneCourse."""

    type_key = "capstone"
    type_label = "Capstone"

    def assessment_weights(self) -> tuple:
        return CAPSTONE_WEIGHTS

    def describe(self) -> str:
        return super().describe() + " - includes a final project"


class Enrollment:
    def __init__(self, student_id, course_id, enrolled_on=None, status="Enrolled", enrollment_id=None):
        self.id = enrollment_id
        self.student_id = student_id
        self.course_id = course_id
        self.enrolled_on = enrolled_on or date.today()
        self.status = status

    @property
    def id(self):
        return self.__id

    @id.setter
    def id(self, value) -> None:
        self.__id = None if value is None else to_int(value, "ID")

    @property
    def student_id(self) -> int:
        return self._student_id

    @student_id.setter
    def student_id(self, value) -> None:
        self._student_id = to_int(value, "Student")

    @property
    def course_id(self) -> int:
        return self._course_id

    @course_id.setter
    def course_id(self, value) -> None:
        self._course_id = to_int(value, "Course")

    @property
    def enrolled_on(self) -> date:
        return self._enrolled_on

    @enrolled_on.setter
    def enrolled_on(self, value) -> None:
        self._enrolled_on = not_in_future(to_date(value, "Enrolment date"), "Enrolment date")

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value) -> None:
        if value not in ENROLLMENT_STATUSES:
            raise ValidationError(f"Status must be one of: {', '.join(ENROLLMENT_STATUSES)}.")
        self._status = value

    def to_dict(self) -> dict:
        return {"student_id": self.student_id, "course_id": self.course_id,
                "enrolled_on": self.enrolled_on, "status": self.status}

    @classmethod
    def from_dict(cls, data: dict) -> "Enrollment":
        return cls(data.get("student_id"), data.get("course_id"), data.get("enrolled_on"),
                   data.get("status", "Enrolled"), data.get("id"))

    def __str__(self) -> str:
        return f"Enrollment #{self.id or 'new'}: student {self.student_id} in course {self.course_id} ({self.status})"


class Assessment:
    """One score (0-100) for one assessment type within one enrollment."""

    def __init__(self, enrollment_id, assessment_type, score, assessed_on=None, assessment_id=None):
        self.id = assessment_id
        self.enrollment_id = enrollment_id
        self.assessment_type = assessment_type
        self.score = score
        self.assessed_on = assessed_on or date.today()

    @property
    def id(self):
        return self.__id

    @id.setter
    def id(self, value) -> None:
        self.__id = None if value is None else to_int(value, "ID")

    @property
    def enrollment_id(self) -> int:
        return self._enrollment_id

    @enrollment_id.setter
    def enrollment_id(self, value) -> None:
        self._enrollment_id = to_int(value, "Enrolment")

    @property
    def assessment_type(self) -> str:
        return self._assessment_type

    @assessment_type.setter
    def assessment_type(self, value) -> None:
        if value not in ASSESSMENT_TYPES:
            raise ValidationError(f"Assessment type must be one of: {', '.join(ASSESSMENT_TYPES)}.")
        self._assessment_type = value

    @property
    def score(self) -> float:
        return self._score

    @score.setter
    def score(self, value) -> None:
        self._score = to_float(value, "Score", minimum=0, maximum=100)

    @property
    def assessed_on(self) -> date:
        return self._assessed_on

    @assessed_on.setter
    def assessed_on(self, value) -> None:
        self._assessed_on = not_in_future(to_date(value, "Date"), "Date")

    def to_dict(self) -> dict:
        return {"enrollment_id": self.enrollment_id, "assessment_type": self.assessment_type,
                "score": self.score, "assessed_on": self.assessed_on}

    @classmethod
    def from_dict(cls, data: dict) -> "Assessment":
        return cls(data.get("enrollment_id"), data.get("assessment_type"), data.get("score"),
                   data.get("assessed_on"), data.get("id"))

    def __str__(self) -> str:
        return f"{self.assessment_type}: {self.score:g} (enrollment {self.enrollment_id})"
