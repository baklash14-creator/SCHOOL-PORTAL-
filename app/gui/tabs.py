"""Concrete tabs: each one only declares its fields and how to build its model object."""
from __future__ import annotations

from app.gui.crud_tab import CrudTab, FieldSpec
from app.models import (
    ASSESSMENT_TYPES,
    ENROLLMENT_STATUSES,
    SEXES,
    TITLES,
    Assessment,
    Course,
    Department,
    Enrollment,
    Student,
    Teacher,
    ValidationError,
)


def _reg(container):
    return getattr(container, "registry", container)


def _reg_all(container) -> list:
    target = _reg(container)
    if target is None:
        return []
    if hasattr(target, "all"):
        return list(target.all())
    if hasattr(target, "values"):
        return list(target.values())
    if isinstance(target, (list, tuple, set)):
        return list(target)
    return []


def _reg_get(container, item_id):
    target = _reg(container)
    if target is not None and hasattr(target, "get"):
        return target.get(item_id)
    return None


class PortalTab(CrudTab):
    """A CrudTab that can look at the other registries (for names and drop-down lists)."""

    manager_name = ""

    def __init__(self, services, parent=None, *, session=None, read_only: bool = False):
        self._session = session
        # Use the RecordManager (saves to PostgreSQL AND memory), not the bare Registry
        # (memory only) - otherwise adds/updates never reach the database.
        if hasattr(services, "manager_for"):
            manager = services.manager_for(self.manager_name)
        else:
            manager = getattr(services, self.manager_name, None)
        super().__init__(manager, parent, read_only=read_only)
        self._services = services

    def _email_service(self):
        return getattr(self._services, "email", None) or getattr(
            self._services, "mailer", None
        )

    def _send_welcome(self, person, dept_name: str) -> str:
        mailer = self._email_service()
        if mailer is None:
            return "Email service not configured."
        if hasattr(mailer, "send_welcome_email"):
            result = mailer.send_welcome_email(person, dept_name)
            if isinstance(result, tuple) and len(result) == 2:
                return str(result[1])
            return "Welcome email sent." if result else "Welcome email skipped (sandbox)."
        return "Email preview/send ready."

    def _department_options(self) -> list:
        return [
            (d.id, d.name)
            for d in _reg_all(getattr(self._services, "departments", None))
        ]

    def _department_name(self, department_id) -> str:
        department = _reg_get(getattr(self._services, "departments", None), department_id)
        return department.name if department else "?"


class DepartmentsTab(PortalTab):
    title = "Departments"
    manager_name = "departments"
    columns = ("Name",)
    fields = (FieldSpec("name", "Name"),)

    def row_values(self, d: Department) -> list:
        return [d.name]

    def build_item(self, values, item_id=None):
        return Department.from_dict({**values, "id": item_id})


class StudentsTab(PortalTab):
    title = "Students"
    manager_name = "students"
    columns = (
        "Student no.",
        "First name",
        "Last name",
        "Sex",
        "Age",
        "Department",
        "Year",
        "Email",
        "Phone",
    )
    fields = (
        FieldSpec("student_number", "Student number", tooltip="e.g. STU-2026-013"),
        FieldSpec("first_name", "First name"),
        FieldSpec("last_name", "Last name"),
        FieldSpec("sex", "Sex", "choice", options=tuple((s, s) for s in SEXES)),
        FieldSpec("date_of_birth", "Date of birth", "date"),
        FieldSpec("email", "Email", tooltip="e.g. name@school.example"),
        FieldSpec("phone", "Phone", tooltip="Optional, e.g. +232 76 123456"),
        FieldSpec("department_id", "Department", "lookup"),
        FieldSpec("year_level", "Year level", "int", minimum=1, maximum=6),
    )

    def lookup_options(self, key: str) -> list:
        return self._department_options() if key == "department_id" else []

    def row_values(self, s: Student) -> list:
        return [
            s.student_number,
            s.first_name,
            s.last_name,
            s.sex,
            s.age,
            self._department_name(s.department_id),
            s.year_level,
            s.email,
            s.phone,
        ]

    def build_item(self, values, item_id=None):
        return Student.from_dict({**values, "id": item_id})

    def on_created(self, student: Student) -> str:
        auth = getattr(self._services, "auth", None)
        if auth is not None and hasattr(auth, "register_account"):
            try:
                auth.register_account(
                    student.student_number,
                    "student123",
                    "Student",
                    student_id=student.id,
                )
            except Exception:
                pass
        dept = self._department_name(student.department_id)
        email_msg = self._send_welcome(student, dept)
        return f"Student {student.student_number} added (login pw: student123). {email_msg}"


class TeachersTab(PortalTab):
    title = "Teachers"
    manager_name = "teachers"
    columns = ("Title", "First name", "Last name", "Department", "Email", "Phone")
    fields = (
        FieldSpec("title", "Title", "choice", options=tuple((t, t) for t in TITLES)),
        FieldSpec("first_name", "First name"),
        FieldSpec("last_name", "Last name"),
        FieldSpec("email", "Email"),
        FieldSpec("phone", "Phone", tooltip="Optional, e.g. +232 76 123456"),
        FieldSpec("department_id", "Department", "lookup"),
    )

    def lookup_options(self, key: str) -> list:
        return self._department_options() if key == "department_id" else []

    def row_values(self, t: Teacher) -> list:
        return [
            t.title,
            t.first_name,
            t.last_name,
            self._department_name(t.department_id),
            t.email,
            t.phone,
        ]

    def build_item(self, values, item_id=None):
        return Teacher.from_dict({**values, "id": item_id})

    def on_created(self, teacher: Teacher) -> str:
        auth = getattr(self._services, "auth", None)
        if auth is not None and hasattr(auth, "register_account"):
            try:
                auth.register_account(
                    teacher.email,
                    "teacher123",
                    "Teacher",
                    teacher_id=teacher.id,
                )
            except Exception:
                pass
        dept = self._department_name(teacher.department_id)
        email_msg = self._send_welcome(teacher, dept)
        return f"Teacher {teacher.display_name} added (login pw: teacher123). {email_msg}"


class CoursesTab(PortalTab):
    title = "Courses"
    manager_name = "courses"
    columns = (
        "Code",
        "Title",
        "Type",
        "Credits",
        "Capacity",
        "Department",
        "Teacher",
        "Weights",
    )
    fields = (
        FieldSpec("code", "Code", tooltip="2-4 letters then 3 digits, e.g. CS101"),
        FieldSpec("title", "Title"),
        FieldSpec("course_type", "Type", "choice", options=Course.type_options()),
        FieldSpec("credit_hours", "Credit hours", "int", minimum=1, maximum=8),
        FieldSpec("capacity", "Capacity", "int", minimum=1, maximum=500),
        FieldSpec("department_id", "Department", "lookup"),
        FieldSpec("teacher_id", "Teacher", "lookup", tooltip="Optional"),
    )

    def __init__(self, services, parent=None, *, session=None):
        ro = bool(session and not session.is_admin)
        super().__init__(services, parent, session=session, read_only=ro)

    def visible_items(self) -> list:
        items = _reg_all(self._manager)
        if self._session and self._session.is_teacher:
            return [c for c in items if c.teacher_id == self._session.teacher_id]
        return items

    def lookup_options(self, key: str) -> list:
        if key == "department_id":
            return self._department_options()
        if key == "teacher_id":
            return [(None, "Unassigned")] + [
                (t.id, t.display_name)
                for t in _reg_all(getattr(self._services, "teachers", None))
            ]
        return []

    def row_values(self, c: Course) -> list:
        teacher = _reg_get(getattr(self._services, "teachers", None), c.teacher_id)
        weights = ", ".join(f"{kind} {weight}%" for kind, weight in c.assessment_weights())
        return [
            c.code,
            c.title,
            c.type_label,
            c.credit_hours,
            c.capacity,
            self._department_name(c.department_id),
            teacher.display_name if teacher else "Unassigned",
            weights,
        ]

    def build_item(self, values, item_id=None):
        return Course.from_dict({**values, "id": item_id})


class EnrollmentsTab(PortalTab):
    title = "Enrollments"
    manager_name = "enrollments"
    columns = ("Student", "Course", "Enrolled on", "Status")
    fields = (
        FieldSpec("student_id", "Student", "lookup"),
        FieldSpec("course_id", "Course", "lookup"),
        FieldSpec("enrolled_on", "Enrolled on", "date"),
        FieldSpec(
            "status", "Status", "choice", options=tuple((s, s) for s in ENROLLMENT_STATUSES)
        ),
    )

    def __init__(self, services, parent=None, *, session=None):
        ro = bool(session and not session.is_admin)
        super().__init__(services, parent, session=session, read_only=ro)

    def visible_items(self) -> list:
        items = _reg_all(self._manager)
        if not self._session or self._session.is_admin:
            return items
        if self._session.is_student:
            return [e for e in items if e.student_id == self._session.student_id]
        if self._session.is_teacher:
            my_cids = {
                c.id
                for c in _reg_all(getattr(self._services, "courses", None))
                if c.teacher_id == self._session.teacher_id
            }
            return [e for e in items if e.course_id in my_cids]
        return items

    def lookup_options(self, key: str) -> list:
        s = self._services
        if key == "student_id":
            return [
                (x.id, f"{x.full_name} ({x.student_number})")
                for x in _reg_all(getattr(s, "students", None))
            ]
        if key == "course_id":
            return [
                (c.id, f"{c.code} - {c.title}")
                for c in _reg_all(getattr(s, "courses", None))
            ]
        return []

    def row_values(self, e: Enrollment) -> list:
        s = self._services
        student = _reg_get(getattr(s, "students", None), e.student_id)
        course = _reg_get(getattr(s, "courses", None), e.course_id)
        return [
            student.full_name if student else "?",
            course.code if course else "?",
            e.enrolled_on.isoformat(),
            e.status,
        ]

    def build_item(self, values, item_id=None):
        return Enrollment.from_dict({**values, "id": item_id})


class ResultsTab(PortalTab):
    title = "Results"
    manager_name = "assessments"
    columns = ("Student", "Course", "Assessment", "Score", "Date", "Weight in course")
    fields = (
        FieldSpec("enrollment_id", "Student / course", "lookup"),
        FieldSpec(
            "assessment_type",
            "Assessment",
            "choice",
            options=tuple((a, a) for a in ASSESSMENT_TYPES),
        ),
        FieldSpec("score", "Score (0-100)", "float", minimum=0, maximum=100),
        FieldSpec("assessed_on", "Date", "date"),
    )

    def __init__(self, services, parent=None, *, session=None):
        ro = bool(session and session.is_student)
        super().__init__(services, parent, session=session, read_only=ro)

    def visible_items(self) -> list:
        items = _reg_all(self._manager)
        if not self._session or self._session.is_admin:
            return items
        if self._session.is_student:
            my_eids = {
                e.id
                for e in _reg_all(getattr(self._services, "enrollments", None))
                if e.student_id == self._session.student_id
            }
            return [a for a in items if a.enrollment_id in my_eids]
        if self._session.is_teacher:
            my_cids = {
                c.id
                for c in _reg_all(getattr(self._services, "courses", None))
                if c.teacher_id == self._session.teacher_id
            }
            my_eids = {
                e.id
                for e in _reg_all(getattr(self._services, "enrollments", None))
                if e.course_id in my_cids
            }
            return [a for a in items if a.enrollment_id in my_eids]
        return items

    def _enrollment_parts(self, enrollment_id):
        s = self._services
        enrollment = _reg_get(getattr(s, "enrollments", None), enrollment_id)
        if enrollment is None:
            return None, None
        return (
            _reg_get(getattr(s, "students", None), enrollment.student_id),
            _reg_get(getattr(s, "courses", None), enrollment.course_id),
        )

    def lookup_options(self, key: str) -> list:
        if key != "enrollment_id":
            return []
        options = []
        for e in _reg_all(getattr(self._services, "enrollments", None)):
            student, course = self._enrollment_parts(e.id)
            if student and course:
                options.append((e.id, f"{student.full_name} - {course.code} ({e.status})"))
        return options

    def row_values(self, a: Assessment) -> list:
        student, course = self._enrollment_parts(a.enrollment_id)
        weight = (
            dict(course.assessment_weights()).get(a.assessment_type, "-")
            if course
            else "?"
        )
        return [
            student.full_name if student else "?",
            course.code if course else "?",
            a.assessment_type,
            f"{a.score:g}",
            a.assessed_on.isoformat(),
            f"{weight}%" if weight != "-" else "not used",
        ]

    def build_item(self, values, item_id=None):
        return Assessment.from_dict({**values, "id": item_id})

    def before_save(self, a: Assessment) -> None:
        _, course = self._enrollment_parts(a.enrollment_id)
        if course and a.assessment_type not in dict(course.assessment_weights()):
            raise ValidationError(
                f"{a.assessment_type} is not used by {course.type_label.lower()} courses ({course.code})."
            )

    def after_save(self, a: Assessment) -> str:
        _, course = self._enrollment_parts(a.enrollment_id)
        scores = {
            x.assessment_type: x.score
            for x in _reg_all(getattr(self._services, "assessments", None))
            if x.enrollment_id == a.enrollment_id
        }
        mark = course.final_mark(scores) if course else None
        if mark is None:
            return "Saved."
        return f"Saved. Final mark so far: {mark:g} (grade {Course.letter_grade(mark)})."