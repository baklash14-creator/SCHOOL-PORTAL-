
"""Central services container for the School Portal application."""
from __future__ import annotations

from app.database import Database, DatabaseConfig
from app.email_service import WelcomeEmailService
from app.registry import RecordManager
from app.repositories import (
    AssessmentRepository,
    CourseRepository,
    DepartmentRepository,
    EnrollmentRepository,
    ReportRepository,
    StudentRepository,
    TeacherRepository,
)


class Services:
    """Manages repositories, record managers, and domain services for the application."""

    def __init__(self, db: Database | None = None) -> None:
        self.db = db or Database(DatabaseConfig.from_env())

        self._managers = {
            "departments": RecordManager(DepartmentRepository(self.db)),
            "teachers": RecordManager(TeacherRepository(self.db)),
            "students": RecordManager(StudentRepository(self.db)),
            "courses": RecordManager(CourseRepository(self.db)),
            "enrollments": RecordManager(EnrollmentRepository(self.db)),
            "assessments": RecordManager(AssessmentRepository(self.db)),
        }

        self.departments = self._managers["departments"].registry
        self.teachers = self._managers["teachers"].registry
        self.students = self._managers["students"].registry
        self.courses = self._managers["courses"].registry
        self.enrollments = self._managers["enrollments"].registry
        self.assessments = self._managers["assessments"].registry
        self.results = self.assessments

        self.reports = ReportRepository(self.db)
        self.email = WelcomeEmailService()
        self.mailer = self.email

    def manager_for(self, name: str) -> RecordManager:
        return self._managers[name]

    def load_all(self) -> None:
        """Load all records from PostgreSQL into the registries via repositories."""
        for manager in self._managers.values():
            manager.load()


services = Services()