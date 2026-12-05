# Physical Model - School Portal database

PostgreSQL 12+. Script order: `database/01_schema.sql` ... `08_triggers.sql`.
GitHub renders the diagram below automatically.

```mermaid
erDiagram
    departments ||--o{ students : "has"
    departments ||--o{ teachers : "employs"
    departments ||--o{ courses  : "offers"
    teachers    |o--o{ courses  : "teaches"
    course_types ||--o{ courses : "classifies"
    course_types ||--o{ assessment_weights : "defines"
    assessment_types ||--o{ assessment_weights : "weighted in"
    assessment_types ||--o{ assessments : "typed as"
    students    ||--o{ enrollments : "enrols"
    courses     ||--o{ enrollments : "has"
    enrollments ||--o{ assessments : "scored by"

    departments { int id PK
                  varchar name UK }
    students { int id PK
               varchar student_number UK
               varchar first_name
               varchar last_name
               varchar sex
               date date_of_birth
               varchar email UK
               varchar phone
               int department_id FK
               smallint year_level }
    teachers { int id PK
               varchar title
               varchar first_name
               varchar last_name
               varchar email UK
               varchar phone
               int department_id FK }
    courses { int id PK
              varchar code UK
              varchar title
              varchar course_type FK
              smallint credit_hours
              smallint capacity
              int department_id FK
              int teacher_id FK }
    enrollments { int id PK
                  int student_id FK
                  int course_id FK
                  date enrolled_on
                  varchar status }
    assessments { int id PK
                  int enrollment_id FK
                  varchar assessment_type FK
                  numeric score
                  date assessed_on }
    course_types { varchar code PK
                   varchar description }
    assessment_types { varchar code PK }
    assessment_weights { varchar course_type PK
                         varchar assessment_type PK
                         smallint weight }
    audit_log { bigint id PK
                varchar table_name
                varchar action
                int row_id
                jsonb details }
```

## Entities, keys and business rules (Task 1)

| Table | Primary key | Foreign keys | Key rules |
|---|---|---|---|
| departments | id | - | name unique |
| students | id | department_id -> departments (RESTRICT) | student_number and email unique; email format check; sex in (Female, Male); year 1-6 |
| teachers | id | department_id -> departments (RESTRICT) | email unique; title in (Mr., Mrs., Ms., Dr., Prof.) |
| courses | id | course_type -> course_types; department_id -> departments; teacher_id -> teachers (SET NULL) | code like `CS101`; credits 1-8; capacity 1-500 |
| enrollments | id | student_id -> students (RESTRICT); course_id -> courses (RESTRICT) | one row per (student, course); status Enrolled / Completed / Dropped; **course cannot exceed capacity** (trigger) |
| assessments | id | enrollment_id -> enrollments (CASCADE); assessment_type -> assessment_types | one score per (enrolment, type); score 0-100; type must exist for the course type and enrolment must not be dropped (trigger) |
| course_types, assessment_types | code | - | lookup tables |
| assessment_weights | (course_type, assessment_type) | both -> lookup tables | weight 1-100; each course type adds up to 100 |
| audit_log | id | - | filled only by triggers |

Relationships: department 1-N students, teachers, courses; teacher 1-N courses (optional);
student M-N course through **enrollments**; enrolment 1-N assessments.

## Normalisation (to 3NF)

* **1NF** - every column holds one value; no repeating groups (scores are rows in `assessments`, not columns like `quiz1, quiz2`).
* **2NF** - tables with composite keys (`assessment_weights`) have no column that depends on only part of the key.
* **3NF** - no transitive dependencies: a course's weights depend on its *type*, so they live in `assessment_weights` keyed by type, not in `courses`; department names live only in `departments`; final marks, letter grades and GPA are **derived** by functions (`fn_final_mark`, `fn_letter_grade`, `fn_student_gpa`) and never stored, so they cannot go out of date.

## Data requirements of the Python application

| Python class (app/models) | Table | Notes |
|---|---|---|
| Department | departments | |
| Student (Person) | students | `to_dict()` / `from_dict()` map 1:1 to columns |
| Teacher (Person) | teachers | |
| TheoryCourse, PracticalCourse, CapstoneCourse (Course) | courses | the subclass is stored in `course_type` |
| Enrollment | enrollments | |
| Assessment | assessments | |
| tuples `THEORY_WEIGHTS` etc. | assessment_weights | checked equal by a unit test |

## Advanced features at a glance (Task 4)

| Feature | Objects |
|---|---|
| Views | `v_enrollment_details`, `v_student_results`, `v_course_summary`, `v_student_gpa` |
| Indexes | 9 (foreign keys, name search on `lower(last_name)`, partial index on active enrolments, audit lookup) |
| Functions | `fn_letter_grade`, `fn_grade_points`, `fn_final_mark`, `fn_student_gpa`, `fn_get_transcript` |
| Stored procedures | `sp_enroll_student`, `sp_transfer_student`, `sp_record_score`, `sp_close_course` |
| Triggers | capacity check, assessment rules, email lower-casing, `updated_at`, audit log on 5 tables |
| Transactions | `database/queries/transactions_demo.sql` (COMMIT, ROLLBACK, SAVEPOINT, all-or-nothing transfer) |
