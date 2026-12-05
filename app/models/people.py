"""People in the portal: an abstract Person with Student and Teacher subclasses."""
from __future__ import annotations

import re
from abc import ABC, abstractmethod
from datetime import date

from .base import Auditable, ValidationError, clean_text, not_in_future, to_date, to_int

# Tuples hold immutable reference values (Task 3 extra credit).
SEXES = ("Female", "Male")
TITLES = ("Mr.", "Mrs.", "Ms.", "Dr.", "Prof.")

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_STUDENT_NUMBER = re.compile(r"[A-Z0-9\-]{3,20}")


class Person(ABC):
    """Abstract base class for everyone who has an account in the portal."""

    _total_created = 0  # class attribute shared by all Person objects

    def __init__(self, first_name, last_name, email, phone="", person_id=None):
        super().__init__()  # cooperates with mixins such as Auditable
        self.id = person_id
        self.first_name = first_name
        self.last_name = last_name
        self.email = email
        self.phone = phone
        Person._total_created += 1

    # ---- encapsulation: private id + validated properties -------------------
    @property
    def id(self):
        return self.__id  # name-mangled private attribute

    @id.setter
    def id(self, value) -> None:
        self.__id = None if value is None else to_int(value, "ID")

    @property
    def first_name(self) -> str:
        return self._first_name

    @first_name.setter
    def first_name(self, value) -> None:
        self._first_name = clean_text(value, "First name", max_len=60)

    @property
    def last_name(self) -> str:
        return self._last_name

    @last_name.setter
    def last_name(self, value) -> None:
        self._last_name = clean_text(value, "Last name", max_len=60)

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value) -> None:
        self._email = self.validate_email(value)

    @property
    def phone(self) -> str:
        return self._phone

    @phone.setter
    def phone(self, value) -> None:
        self._phone = self.validate_phone(value)

    @property
    def full_name(self) -> str:
        return f"{self._first_name} {self._last_name}"

    # ---- static / class methods ---------------------------------------------
    @staticmethod
    def validate_email(email) -> str:
        text = ("" if email is None else str(email)).strip().lower()
        if len(text) > 120 or not _EMAIL.fullmatch(text):
            raise ValidationError("Enter a valid email address, e.g. name@school.example.")
        return text

    @staticmethod
    def validate_phone(phone) -> str:
        """Return a cleaned phone number ('' is allowed) or raise ValidationError."""
        text = "" if phone is None else str(phone).strip()
        if not text:
            return ""
        digits = re.sub(r"\D", "", text)
        if not re.fullmatch(r"\+?[\d\s\-]+", text) or not 7 <= len(digits) <= 15:
            raise ValidationError("Phone must contain 7-15 digits, e.g. +232 76 123456.")
        return text

    @classmethod
    def total_created(cls) -> int:
        return Person._total_created

    # ---- abstract interface (polymorphism) ----------------------------------
    @abstractmethod
    def describe(self) -> str:
        """One-line description; every subclass words it differently."""

    @abstractmethod
    def to_dict(self) -> dict:
        """Column -> value mapping (without id) for the database layer."""

    @classmethod
    @abstractmethod
    def from_dict(cls, data: dict) -> "Person":
        """Build an object from a database row or GUI form."""

    def __str__(self) -> str:
        return self.describe()

    def __repr__(self) -> str:
        return f"<{type(self).__name__} id={self.id} {self.full_name!r}>"


class Student(Person, Auditable):
    """Single inheritance from Person + multiple inheritance with Auditable."""

    def __init__(self, student_number, first_name, last_name, sex, date_of_birth, email,
                 department_id, year_level=1, phone="", person_id=None):
        super().__init__(first_name, last_name, email, phone, person_id)
        self.student_number = student_number
        self.sex = sex
        self.date_of_birth = date_of_birth
        self.department_id = department_id
        self.year_level = year_level

    @property
    def student_number(self) -> str:
        return self._student_number

    @student_number.setter
    def student_number(self, value) -> None:
        text = clean_text(value, "Student number", max_len=20).upper()
        if not _STUDENT_NUMBER.fullmatch(text):
            raise ValidationError("Student number may only use letters, digits and hyphens, e.g. STU-2026-001.")
        self._student_number = text

    @property
    def sex(self) -> str:
        return self._sex

    @sex.setter
    def sex(self, value) -> None:
        if value not in SEXES:
            raise ValidationError(f"Sex must be one of: {', '.join(SEXES)}.")
        self._sex = value

    @property
    def date_of_birth(self) -> date:
        return self._date_of_birth

    @date_of_birth.setter
    def date_of_birth(self, value) -> None:
        self._date_of_birth = not_in_future(to_date(value, "Date of birth"), "Date of birth")

    @property
    def department_id(self) -> int:
        return self._department_id

    @department_id.setter
    def department_id(self, value) -> None:
        self._department_id = to_int(value, "Department")

    @property
    def year_level(self) -> int:
        return self._year_level

    @year_level.setter
    def year_level(self, value) -> None:
        self._year_level = to_int(value, "Year level", minimum=1, maximum=6)

    @staticmethod
    def calculate_age(born: date, today: date | None = None) -> int:
        today = today or date.today()
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

    @property
    def age(self) -> int:
        return self.calculate_age(self._date_of_birth)

    @classmethod
    def generate_number(cls, year: int, sequence: int) -> str:
        """Build a student number such as STU-2026-007."""
        return f"STU-{year}-{sequence:03d}"

    def describe(self) -> str:
        return (f"Student {self.student_number}: {self.full_name}, year {self.year_level}, "
                f"age {self.age}")

    def to_dict(self) -> dict:
        return {"student_number": self.student_number, "first_name": self.first_name,
                "last_name": self.last_name, "sex": self.sex,
                "date_of_birth": self.date_of_birth, "email": self.email, "phone": self.phone,
                "department_id": self.department_id, "year_level": self.year_level}

    @classmethod
    def from_dict(cls, data: dict) -> "Student":
        student = cls(data.get("student_number"), data.get("first_name"), data.get("last_name"),
                      data.get("sex"), data.get("date_of_birth"), data.get("email"),
                      data.get("department_id"), data.get("year_level", 1),
                      phone=data.get("phone", ""), person_id=data.get("id"))
        student.created_at = data.get("created_at")
        return student


class Teacher(Person):
    """Hierarchical inheritance: a second child of Person."""

    def __init__(self, title, first_name, last_name, email, department_id, phone="", person_id=None):
        super().__init__(first_name, last_name, email, phone, person_id)
        self.title = title
        self.department_id = department_id

    @property
    def title(self) -> str:
        return self._title

    @title.setter
    def title(self, value) -> None:
        if value not in TITLES:
            raise ValidationError(f"Title must be one of: {', '.join(TITLES)}.")
        self._title = value

    @property
    def department_id(self) -> int:
        return self._department_id

    @department_id.setter
    def department_id(self, value) -> None:
        self._department_id = to_int(value, "Department")

    @property
    def display_name(self) -> str:
        return f"{self.title} {self.full_name}"

    def describe(self) -> str:
        return f"Teacher: {self.display_name} <{self.email}>"

    def to_dict(self) -> dict:
        return {"title": self.title, "first_name": self.first_name, "last_name": self.last_name,
                "email": self.email, "phone": self.phone, "department_id": self.department_id}

    @classmethod
    def from_dict(cls, data: dict) -> "Teacher":
        return cls(data.get("title"), data.get("first_name"), data.get("last_name"),
                   data.get("email"), data.get("department_id"), phone=data.get("phone", ""),
                   person_id=data.get("id"))
