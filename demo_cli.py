"""Console demo of the OOP layer (no database or GUI needed).   Run:  python demo_cli.py"""
from datetime import date

from app.models import (Assessment, CapstoneCourse, Course, Department, PracticalCourse, Person,
                        Student, Teacher, TheoryCourse, ValidationError)
from app.registry import Registry


def heading(text: str) -> None:
    print(f"\n=== {text} ===")


def main() -> None:
    heading("Task 2: objects and interaction")
    student = Student("STU-2026-001", "Aminata", "Kamara", "Female", date(2007, 3, 14),
                      "Aminata.Kamara@School.Example", department_id=1, person_id=1)
    teacher = Teacher("Mr.", "Alpha", "Conteh", "alpha.conteh@school.example", 1, person_id=1)
    print(student)
    print(teacher)
    print("Email cleaned by the setter:", student.email)
    print("Static method -> Student.calculate_age(2007-03-14, 2026-11-30):",
          Student.calculate_age(date(2007, 3, 14), date(2026, 11, 30)))
    print("Class method  -> Student.generate_number(2026, 13):", Student.generate_number(2026, 13))
    print("Class method  -> Person.total_created():", Person.total_created())
    print("Multiple inheritance -> Student MRO:", [c.__name__ for c in Student.__mro__])
    print("Mixin method  ->", student.audit_line())

    heading("Task 4: encapsulation")
    for label, action in (
        ("future birth date", lambda: setattr(student, "date_of_birth", date(2999, 1, 1))),
        ("bad email", lambda: Student("STU-2026-002", "A", "B", "Male", date(2006, 1, 1), "oops", 1)),
        ("year level 9", lambda: setattr(student, "year_level", 9)),
    ):
        try:
            action()
        except ValidationError as exc:
            print(f"Rejected ({label}):", exc)

    heading("Tasks 5 and 6: inheritance, super(), polymorphism, abstract classes")
    try:
        Course("CS101", "x", 3, 30, 1)  # type: ignore[abstract]
    except TypeError as exc:
        print("Abstract class cannot be instantiated:", exc)
    courses = [
        Course.create("theory", code="MTH101", title="Mathematics I", credit_hours=3, capacity=40, department_id=2),
        Course.create("practical", code="CS101", title="Introduction to Programming", credit_hours=4, capacity=30, department_id=1),
        Course.create("capstone", code="CS499", title="Final Year Capstone", credit_hours=6, capacity=3, department_id=1),
    ]
    for course in courses:  # same call, different behaviour per subclass
        print(course.describe())
        print("   weights:", ", ".join(f"{k} {w}%" for k, w in course.assessment_weights()))
    print("Multilevel: CapstoneCourse -> PracticalCourse -> Course:",
          issubclass(CapstoneCourse, PracticalCourse) and issubclass(PracticalCourse, Course))
    scores = {"Assignment": 78, "Practical": 85, "Exam": 72}
    mark = courses[1].final_mark(scores)
    print(f"final_mark({scores}) = {mark} -> grade {Course.letter_grade(mark)}")
    print("Partial scores {'Assignment': 55, 'Practical': 62} =", courses[1].final_mark({"Assignment": 55, "Practical": 62}))

    heading("Task 3: data structures (dict-backed registry)")
    registry = Registry()
    for i, course in enumerate(courses, start=1):
        course.id = i
        registry.add(course)
    print("Added   :", len(registry), "courses")
    registry.update(Course.create("theory", code="MTH101", title="Mathematics I (revised)",
                                  credit_hours=3, capacity=45, department_id=2, course_id=1))
    print("Updated :", registry.get(1))
    registry.delete(3)
    print("Deleted : CS499 ->", 3 not in registry)
    print("Found   :", [c.code for c in registry.find(lambda c: c.credit_hours >= 4)])
    print("Display :")
    for line in registry.display():
        print("  ", line)

    heading("An assessment score")
    print(Assessment(1, "Exam", 72.5))
    print("Tuple of valid statuses is immutable:", ("Enrolled", "Completed", "Dropped"))


if __name__ == "__main__":
    main()
