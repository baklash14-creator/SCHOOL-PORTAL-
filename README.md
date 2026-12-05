# School Portal - Student Learning Portal

Joint project for **PROG211 Object-Oriented Programming 1** and **DCOMP 114 Database Systems**
(same group, same topic): a Student Learning Portal for a school or college.

| Layer | Technology | Where |
|---|---|---|
| Application / front end | **Python** (OOP) + **PyQt6** | `app/`, `main.py` |
| Back end | **PostgreSQL** database | `database/` |
| Link | psycopg2 (parameterised SQL) | `app/database.py`, `app/repositories.py` |

**Group members:** `<name 1>`, `<name 2>`, `<name 3>`

The portal manages departments, students, teachers, courses, enrolments and assessment scores.
Final marks, grades and GPA are calculated **inside PostgreSQL**; the GUI displays them.

## Quick start
1. Install Python 3.10+ and PostgreSQL 12+.
2. Create the database: `createdb school_portal` (or use pgAdmin).
3. `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and set `DB_PASSWORD`.
5. `python main.py --init-db` - runs `database/01_...` to `08_...` in order (tables, reference data, indexes, functions, views, procedures, sample data, triggers).
6. `python main.py` - starts the GUI.

Other commands: `python demo_cli.py` (console demo of the OOP concepts), `python -m unittest discover -v` (Python tests, no database needed), `python scripts/run_db_tests.py` (20 database tests, saves `database/tests/test_results.txt`).

## Database Systems brief (DCOMP 114)

| Requirement | File |
|---|---|
| Physical model, relational schema, 3NF, business rules, data requirements | `docs/physical_model.md` |
| Script to create the database and tables | `database/01_schema.sql` (+ `02_reference_data.sql`) |
| Sample data | `database/07_seed.sql` (12 students, 4 teachers, 6 courses, enrolments, scores) |
| SQL queries used in the project | `database/queries/queries.sql` |
| Views | `database/05_views.sql` |
| Indexes | `database/03_indexes.sql` |
| Functions / stored procedures | `database/04_functions.sql`, `database/06_procedures.sql` |
| Triggers | `database/08_triggers.sql` |
| Transactions (BEGIN, COMMIT, ROLLBACK, SAVEPOINT) | `database/queries/transactions_demo.sql` (SQL demos); in Python: `ReportRepository.transfer_student`, `enroll_many`, `record_scores` (all-or-nothing) |
| Database testing results | `database/tests/db_tests.sql`, `scripts/run_db_tests.py` -> `database/tests/test_results.txt` |
| Frontend-database integration | `app/database.py`, `app/repositories.py`, `app/services.py`, `app/gui/` |

**Main database features:** foreign keys with `RESTRICT`/`CASCADE`/`SET NULL`; CHECK and UNIQUE constraints; a trigger that stops a course exceeding its capacity; a trigger that rejects scores that do not fit the course type; an audit log filled by triggers; `sp_transfer_student`, which drops one course and enrols in another **all-or-nothing**; a partial index on active enrolments.

**How the database supports the Python app:** each Python class maps to one table (see `docs/physical_model.md`). The GUI saves through repositories, shows the views `v_course_summary` in *Reports*, calls `fn_get_transcript` / `fn_student_gpa` for transcripts and `sp_transfer_student` for transfers. Rules enforced by triggers appear in the GUI as friendly messages (for example *Course CS499 is full (capacity 3)*).

## OOP 1 brief (PROG211)

| Task | Where |
|---|---|
| 1 GUI: forms, tables, CRUD buttons | `app/gui/crud_tab.py` (reusable tab), `tabs.py`, `report_tab.py`, `main_window.py` |
| 2 Classes and objects (instance, class, static methods) | `app/models/`: `Person`, `Student`, `Teacher`, `Department`, `Course` (+3 subclasses), `Enrollment`, `Assessment`. Static: `Person.validate_email`, `Student.calculate_age`, `Course.letter_grade`. Class: `Student.generate_number`, `Course.create`, `Person.total_created` |
| 3 Data structures | `app/registry.py` (`Registry` = dict keyed by id; `RecordManager`); tuples such as `THEORY_WEIGHTS`, `SEXES` |
| 4 Encapsulation | private `__id` and `_attributes` with validating `@property` setters in every model |
| 5 Inheritance | multiple: `Student(Person, Auditable)`; hierarchical: `Student`/`Teacher` from `Person`; multilevel: `Course -> PracticalCourse -> CapstoneCourse`; `super()` in constructors and `CapstoneCourse.describe()` |
| 6 Polymorphism and interfaces | abstract `Person` (`describe`, `to_dict`, `from_dict`), abstract `Course` (`assessment_weights`), abstract `BaseRepository` |
| 7 PostgreSQL | everything under `database/` |

## Architecture
```
PyQt6 GUI  ->  RecordManager (Registry in memory + Repository)  ->  psycopg2  ->  PostgreSQL
 app/gui         app/registry.py, app/services.py                app/database.py   tables, views,
                       \-> domain models (app/models) <-/                            functions, triggers
```

## Example usage
**GUI:** *Departments* already has four sample departments. In *Students* add `STU-2026-013`, Joseph Kamara, born 2007-05-01, Computer Science, year 1, then **Add new**. In *Enrollments* choose the student and `CS499` and press **Add new**: PostgreSQL refuses it and the GUI shows *Course CS499 is full (capacity 3).* Choose `CS101` instead and it saves. In *Results* add an `Exam` score of 72 for that enrolment; the status bar shows the final mark so far. Open *Reports*, pick the student and press **Show transcript** to see marks, grades and GPA computed by the database.

**SQL** (psql / pgAdmin): `SELECT * FROM v_course_summary;`, `SELECT * FROM fn_get_transcript(1);`, `CALL sp_transfer_student(1, 4, 2);` - more in `database/queries/queries.sql`.

**Console demo** (`python demo_cli.py`, abridged):
```
Student STU-2026-001: Aminata Kamara, year 1, age 19
Multiple inheritance -> Student MRO: ['Student', 'Person', 'ABC', 'Auditable', 'object']
Rejected (future birth date): Date of birth cannot be in the future.
CS499 Final Year Capstone (Capstone, 6 credits) - includes a final project
   weights: Assignment 10%, Practical 20%, Project 40%, Exam 30%
final_mark({'Assignment': 78, 'Practical': 85, 'Exam': 72}) = 79.7 -> grade B
```

## Digital Public Goods (DPG) alignment
| DPG indicator | How the portal addresses it |
|---|---|
| Relevance to the SDGs | SDG 4 (Quality Education): tracks enrolment and learning results |
| Open licence | MIT (`LICENSE`) |
| Clear ownership | Group members named in this README and the licence |
| Platform independence | Open-source stack only (Python, PyQt6, PostgreSQL); Windows, macOS, Linux |
| Documentation | This README, `docs/physical_model.md`, commented SQL, docstrings, tests |
| Mechanism to extract data | Views, plain SQL, CSV export from every GUI table |
| Privacy and applicable laws | Credentials only in `.env` (git-ignored); parameterised SQL; minimal personal data; audit log; the app warns that exports hold personal data. Real deployments need consent, access control and a legal basis |
| Standards and best practice | SQL, ISO 8601 dates, 3NF schema, PEP 8, automated tests |
| Do no harm by design | Validation in the models, GUI and database; confirmation before delete; foreign keys protect history |

Accessibility: labelled controls with tooltips and accessible names, full keyboard use (`Ctrl+F` search, `F5` reload, tab mnemonics).

## Submitting
Both briefs ask for a GitHub repository with your lecturer as a collaborator. You may submit this one repository to both modules, or copy `database/`, `docs/` and `scripts/` into the separate Database Systems repository.

## Notes
The sample people are fictional and the example data is for demonstration only. Run `python scripts/run_db_tests.py` on your own PostgreSQL and commit the generated `test_results.txt` as your database testing results.

## Licence
MIT - see `LICENSE`.
