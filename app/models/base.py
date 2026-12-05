"""Shared helpers and the Auditable mixin used across the domain model."""
from __future__ import annotations

from datetime import date, datetime


class ValidationError(ValueError):
    """Raised when an attribute receives a value that breaks a business rule."""


def clean_text(value, field: str, *, required: bool = True, max_len: int = 120) -> str:
    """Strip text and enforce required / maximum-length rules."""
    text = "" if value is None else str(value).strip()
    if required and not text:
        raise ValidationError(f"{field} is required.")
    if len(text) > max_len:
        raise ValidationError(f"{field} must be at most {max_len} characters.")
    return text


def to_int(value, field: str, *, minimum: int = 1, maximum: int | None = None) -> int:
    """Convert to int and check the allowed range."""
    if value is None or str(value).strip() == "":
        raise ValidationError(f"{field} is required.")
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field} must be a whole number.") from exc
    if number < minimum or (maximum is not None and number > maximum):
        if maximum is not None:
            raise ValidationError(f"{field} must be between {minimum} and {maximum}.")
        raise ValidationError(f"{field} must be {minimum} or more.")
    return number


def to_date(value, field: str) -> date:
    """Accept a date, a datetime or an ISO string (YYYY-MM-DD)."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ValidationError(f"{field} must be a valid date (YYYY-MM-DD).") from exc


def not_in_future(value: date, field: str) -> date:
    if value > date.today():
        raise ValidationError(f"{field} cannot be in the future.")
    return value


class Auditable:
    """Mixin that remembers when an object was created (used with multiple inheritance)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._created_at = datetime.now()

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @created_at.setter
    def created_at(self, value) -> None:
        if value is not None:
            self._created_at = value

    def audit_line(self) -> str:
        return f"{type(self).__name__} created {self._created_at:%Y-%m-%d %H:%M}"


def to_float(value, field: str, *, minimum: float = 0.0, maximum: float = 100.0) -> float:
    """Convert to float (Decimal from PostgreSQL is accepted) and check the range."""
    if value is None or str(value).strip() == "":
        raise ValidationError(f"{field} is required.")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field} must be a number.") from exc
    if not minimum <= number <= maximum:
        raise ValidationError(f"{field} must be between {minimum:g} and {maximum:g}.")
    return round(number, 2)
