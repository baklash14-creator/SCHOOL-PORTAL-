import re
import unittest
from datetime import date, timedelta
from pathlib import Path

from app.models import (ASSESSMENT_TYPES, Assessment, Auditable, CapstoneCourse, Course,
                        Department, Enrollment, PracticalCourse, Person, Student, Teacher,
                        TheoryCourse, ValidationError)
from app.models.academic import CAPSTONE_WEIGHTS, PRACTICAL_WEIGHTS, THEORY_WEIGHTS
from app.registry import RecordManager, Registry, RegistryError

ROOT = Path(__file__).resolve().parent.parent


def make_student(**overrides):
    data = dict(student_number="STU-2026-001", first_name="Aminata", last_name="Kamara",
                sex="Female", date_of_birth=date(2007, 3, 14), email="Aminata.Kamara@School.Example",
                department_id=1)
    data.update(overrides)
    return Student(**data)


class FakeRepository:
    """In-memory stand-in for a database repository (same interface)."""

    def __init__(self):
        self.rows, self.next_id = {}, 1

    def get_all(self):
        return list(self.rows.values())

    def add(self, item):
        new_id, self.next_id = self.next_id, self.next_id + 1
        self.rows[new_id] = item
        return new_id

    def update(self, item):
        self.rows[item.id] = item

    def delete(self, item_id):
        del self.rows[item_id]


class PersonTests(unittest.TestCase):
    def test_person_is_abstract(self):
        with self.assertRaises(TypeError):
            Person("A", "B", "a@b.co")

    def test_email_is_validated_and_lowercased(self):
        self.assertEqual(make_student().email, "aminata.kamara@school.example")
        with self.assertRaises(ValidationError):
            make_student(email="not-an-email")

    def test_required_fields_and_phone(self):
        with self.assertRaises(ValidationError):
            make_student(first_name=" ")
        with self.assertRaises(ValidationError):
            make_student(phone="abc")
        with self.assertRaises(ValidationError):
            make_student(student_number="bad number!")
        self.assertEqual(make_student(phone="+232 76 123456").phone, "+232 76 123456")

    def test_future_birth_date_and_year_level(self):
        with self.assertRaises(ValidationError):
            make_student(date_of_birth=date.today() + timedelta(days=1))
        with self.assertRaises(ValidationError):
            make_student(year_level=9)

    def test_static_and_class_methods(self):
        born = date(2007, 3, 14)
        self.assertEqual(Student.calculate_age(born, date(2026, 3, 13)), 18)
        self.assertEqual(Student.calculate_age(born, date(2026, 3, 14)), 19)
        self.assertEqual(Student.generate_number(2026, 7), "STU-2026-007")
        self.assertGreaterEqual(Person.total_created(), 1)

    def test_multiple_inheritance_and_polymorphism(self):
        self.assertIn(Auditable, Student.__mro__)
        teacher = Teacher("Mr.", "Alpha", "Conteh", "alpha@school.example", 1)
        self.assertIn("Student", make_student().describe())
        self.assertIn("Teacher", teacher.describe())
        with self.assertRaises(ValidationError):
            Teacher("Lord", "A", "B", "a@b.co", 1)

    def test_round_trip_and_private_id(self):
        s = make_student(person_id=4)
        again = Student.from_dict({**s.to_dict(), "id": 4})
        self.assertEqual(again.to_dict(), s.to_dict())
        self.assertIn("_Person__id", vars(s))


class CourseTests(unittest.TestCase):
    def make(self, kind="theory", **overrides):
        data = dict(code="cs101", title="Intro", credit_hours=3, capacity=30, department_id=1)
        data.update(overrides)
        return Course.create(kind, **data)

    def test_abstract_and_factory(self):
        with self.assertRaises(TypeError):
            Course("CS101", "x", 3, 30, 1)
        self.assertIsInstance(self.make("theory"), TheoryCourse)
        self.assertIsInstance(self.make("capstone"), CapstoneCourse)
        self.assertTrue(issubclass(CapstoneCourse, PracticalCourse))  # multilevel
        with self.assertRaises(ValidationError):
            self.make("magic")

    def test_validation(self):
        self.assertEqual(self.make().code, "CS101")
        for bad in ({"code": "C1"}, {"code": "CS10"}, {"credit_hours": 0}, {"capacity": 0}):
            with self.assertRaises(ValidationError):
                self.make(**bad)
        self.assertIsNone(self.make(teacher_id="").teacher_id)

    def test_weights_sum_to_100_and_differ(self):
        for weights in (THEORY_WEIGHTS, PRACTICAL_WEIGHTS, CAPSTONE_WEIGHTS):
            self.assertEqual(sum(w for _, w in weights), 100)
            self.assertTrue(all(kind in ASSESSMENT_TYPES for kind, _ in weights))
        self.assertNotEqual(self.make("theory").assessment_weights(),
                            self.make("practical").assessment_weights())

    def test_python_weights_match_sql_reference_data(self):
        sql = (ROOT / "database" / "02_reference_data.sql").read_text(encoding="utf-8")
        rows = re.findall(r"\('(\w+)',\s*'(\w+)',\s*(\d+)\)", sql)
        from_sql = {}
        for course_type, kind, weight in rows:
            from_sql.setdefault(course_type, []).append((kind, int(weight)))
        self.assertEqual(from_sql["theory"], list(THEORY_WEIGHTS))
        self.assertEqual(from_sql["practical"], list(PRACTICAL_WEIGHTS))
        self.assertEqual(from_sql["capstone"], list(CAPSTONE_WEIGHTS))

    def test_final_mark_matches_sql_examples(self):
        practical = self.make("practical")
        self.assertEqual(practical.final_mark({"Assignment": 78, "Practical": 85, "Exam": 72}), 79.70)
        self.assertEqual(practical.final_mark({"Assignment": 55, "Practical": 62}), 60.00)
        self.assertIsNone(practical.final_mark({}))
        self.assertIsNone(practical.final_mark({"Quiz": 90}))  # not a practical assessment

    def test_letter_grade_boundaries(self):
        g = Course.letter_grade
        self.assertEqual([g(80), g(79.99), g(70), g(60), g(50), g(49.99), g(None)],
                         ["A", "B", "B", "C", "D", "F", None])
        self.assertEqual(Course.grade_points(85), 4)

    def test_super_call_in_capstone(self):
        text = self.make("capstone").describe()
        self.assertIn("Capstone", text)
        self.assertIn("final project", text)

    def test_round_trip(self):
        c = self.make("capstone", course_id=3, teacher_id=2)
        again = Course.from_dict({**c.to_dict(), "id": 3})
        self.assertIsInstance(again, CapstoneCourse)
        self.assertEqual(again.to_dict(), c.to_dict())

    def test_seats(self):
        self.assertTrue(self.make(capacity=3).has_seats(2))
        self.assertFalse(self.make(capacity=3).has_seats(3))


class EnrollmentAssessmentTests(unittest.TestCase):
    def test_enrollment(self):
        self.assertEqual(Enrollment(1, 2).status, "Enrolled")
        with self.assertRaises(ValidationError):
            Enrollment(1, 2, status="Maybe")
        with self.assertRaises(ValidationError):
            Enrollment(None, 2)

    def test_assessment(self):
        self.assertEqual(Assessment(1, "Quiz", "75.5").score, 75.5)
        with self.assertRaises(ValidationError):
            Assessment(1, "Quiz", 101)
        with self.assertRaises(ValidationError):
            Assessment(1, "Pop quiz", 50)
        with self.assertRaises(ValidationError):
            Assessment(1, "Quiz", 50, date.today() + timedelta(days=1))


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.reg = Registry()
        self.reg.add(Department("Computer Science", 1))
        self.reg.add(Department("Mathematics", 2))

    def test_crud_find_display(self):
        with self.assertRaises(RegistryError):
            self.reg.add(Department("Dup", 1))
        self.reg.update(Department("CS", 1))
        self.assertEqual(self.reg.get(1).name, "CS")
        self.assertEqual(len(self.reg.find(lambda d: "Math" in d.name)), 1)
        self.reg.delete(2)
        self.assertEqual(self.reg.display(), ["Department: CS"])
        with self.assertRaises(RegistryError):
            self.reg.delete(99)

    def test_manager_keeps_repository_and_registry_in_step(self):
        manager = RecordManager(FakeRepository())
        dept = manager.add(Department("Business"))
        self.assertEqual(dept.id, 1)
        manager.update(Department("Business Admin", 1))
        self.assertEqual(manager.registry.get(1).name, "Business Admin")
        manager.delete(1)
        self.assertEqual(len(manager.registry), 0)




class WelcomeEmailTests(unittest.TestCase):
    def test_builds_personalized_student_welcome_email(self):
        from app.email_service import SmtpConfig, WelcomeEmailService
        svc = WelcomeEmailService(SmtpConfig("", 587, "", "", "Portal Admin"))
        student = make_student(first_name="Fatmata", last_name="Sesay", email="fatmata@school.example")
        msg = svc.build_welcome_message(student, "Computer Science")
        self.assertEqual(msg["To"], "fatmata@school.example")
        self.assertIn("Welcome to the Student Learning Portal, Fatmata!", msg["Subject"])
        html = msg.get_payload(1).get_payload(decode=True).decode("utf-8")
        self.assertIn("Fatmata Sesay", html)
        self.assertIn("Computer Science", html)

    def test_sandbox_fallback_when_smtp_not_configured(self):
        from app.email_service import SmtpConfig, WelcomeEmailService
        svc = WelcomeEmailService(SmtpConfig("", 587, "", "", "Portal Admin"))
        sent, status = svc.send_welcome_email(make_student(), "Computer Science")
        self.assertFalse(sent)
        self.assertIn("simulated", status)




class AuthServiceTests(unittest.TestCase):
    def test_password_hashing_and_session_roles(self):
        from app.auth import UserSession, hash_password
        h1 = hash_password("admin123")
        h2 = hash_password("admin123")
        self.assertEqual(h1, h2)
        self.assertNotEqual(h1, "admin123")

        admin = UserSession(1, "admin", "Admin", "System Administrator")
        self.assertTrue(admin.is_admin)
        self.assertFalse(admin.is_teacher)

        teacher = UserSession(2, "alpha.conteh@school.example", "Teacher", "Mr. Alpha Conteh", teacher_id=1)
        self.assertTrue(teacher.is_teacher)

        student = UserSession(3, "STU-2026-001", "Student", "Aminata Kamara", student_id=1)
        self.assertTrue(student.is_student)


if __name__ == "__main__":
    unittest.main()
