-- Database tests. Everything runs inside one transaction that is ROLLED BACK at the end,
-- so your data is never changed.   Run:  psql -d school_portal -f database/tests/db_tests.sql
-- or:  python scripts/run_db_tests.py   (also saves database/tests/test_results.txt)

BEGIN;
CREATE TEMP TABLE test_results (id SERIAL, name TEXT, passed BOOLEAN) ON COMMIT DROP;

-- T01 reference data: every course type's weights add up to 100
DO $$ BEGIN
    INSERT INTO test_results (name, passed)
    SELECT 'T01 weights sum to 100 for every course type',
           COUNT(*) = 3 AND bool_and(total = 100)
    FROM (SELECT course_type, SUM(weight) AS total FROM assessment_weights GROUP BY course_type) x;
END $$;

-- T02 letter grade boundaries
DO $$ BEGIN
    INSERT INTO test_results (name, passed) VALUES
    ('T02 fn_letter_grade boundaries (80=A, 79.99=B, 50=D, 49.99=F, NULL=NULL)',
     fn_letter_grade(80) = 'A' AND fn_letter_grade(79.99) = 'B' AND fn_letter_grade(50) = 'D'
     AND fn_letter_grade(49.99) = 'F' AND fn_letter_grade(NULL) IS NULL);
END $$;

-- T03 final mark, full set of scores: (78*20 + 85*50 + 72*30) / 100 = 79.70
DO $$ BEGIN
    INSERT INTO test_results (name, passed) VALUES
    ('T03 fn_final_mark with all scores = 79.70',
     fn_final_mark((SELECT e.id FROM enrollments e JOIN students s ON s.id = e.student_id
                    JOIN courses c ON c.id = e.course_id
                    WHERE s.student_number = 'STU-2026-001' AND c.code = 'CS101')) = 79.70);
END $$;

-- T04 final mark with partial scores uses only the weights present: (55*20 + 62*50) / 70 = 60.00
DO $$ BEGIN
    INSERT INTO test_results (name, passed) VALUES
    ('T04 fn_final_mark with partial scores = 60.00',
     fn_final_mark((SELECT e.id FROM enrollments e JOIN students s ON s.id = e.student_id
                    JOIN courses c ON c.id = e.course_id
                    WHERE s.student_number = 'STU-2026-004' AND c.code = 'CS101')) = 60.00);
END $$;

-- T05 GPA is between 0 and 4 and transcript returns a row per enrolment
DO $$
DECLARE v_id INTEGER := (SELECT id FROM students WHERE student_number = 'STU-2026-001');
BEGIN
    INSERT INTO test_results (name, passed) VALUES
    ('T05 fn_student_gpa in range and transcript has 4 rows',
     fn_student_gpa(v_id) BETWEEN 0 AND 4 AND (SELECT COUNT(*) FROM fn_get_transcript(v_id)) = 4);
END $$;

-- T06 view: CS499 is full
DO $$ BEGIN
    INSERT INTO test_results (name, passed) VALUES
    ('T06 v_course_summary shows CS499 full (3 enrolled, 0 seats left)',
     EXISTS (SELECT 1 FROM v_course_summary WHERE code = 'CS499' AND enrolled = 3 AND seats_left = 0));
END $$;

-- T07 capacity trigger refuses a 4th student in CS499
DO $$
DECLARE v_ok BOOLEAN := FALSE;
BEGIN
    BEGIN
        INSERT INTO enrollments (student_id, course_id)
        VALUES ((SELECT id FROM students WHERE student_number = 'STU-2026-001'),
                (SELECT id FROM courses WHERE code = 'CS499'));
    EXCEPTION WHEN raise_exception THEN v_ok := TRUE;
    END;
    INSERT INTO test_results (name, passed) VALUES ('T07 trigger blocks enrolment in a full course', v_ok);
END $$;

-- T08 assessment trigger: a Project score is not allowed in a theory course
DO $$
DECLARE v_ok BOOLEAN := FALSE;
BEGIN
    BEGIN
        INSERT INTO assessments (enrollment_id, assessment_type, score)
        VALUES ((SELECT e.id FROM enrollments e JOIN students s ON s.id = e.student_id
                 JOIN courses c ON c.id = e.course_id
                 WHERE s.student_number = 'STU-2026-001' AND c.code = 'MTH101'), 'Project', 70);
    EXCEPTION WHEN raise_exception THEN v_ok := TRUE;
    END;
    INSERT INTO test_results (name, passed) VALUES ('T08 trigger rejects an assessment type not used by the course type', v_ok);
END $$;

-- T09 assessment trigger: no scores for a dropped enrolment
DO $$
DECLARE v_ok BOOLEAN := FALSE;
BEGIN
    BEGIN
        INSERT INTO assessments (enrollment_id, assessment_type, score)
        VALUES ((SELECT e.id FROM enrollments e JOIN students s ON s.id = e.student_id
                 JOIN courses c ON c.id = e.course_id
                 WHERE s.student_number = 'STU-2026-007' AND c.code = 'CS102'), 'Quiz', 60);
    EXCEPTION WHEN raise_exception THEN v_ok := TRUE;
    END;
    INSERT INTO test_results (name, passed) VALUES ('T09 trigger rejects a score for a dropped enrolment', v_ok);
END $$;

-- T10 CHECK constraint: score above 100
DO $$
DECLARE v_ok BOOLEAN := FALSE;
BEGIN
    BEGIN
        INSERT INTO assessments (enrollment_id, assessment_type, score)
        VALUES ((SELECT e.id FROM enrollments e JOIN students s ON s.id = e.student_id
                 JOIN courses c ON c.id = e.course_id
                 WHERE s.student_number = 'STU-2026-001' AND c.code = 'MTH101'), 'Exam', 101);
    EXCEPTION WHEN check_violation THEN v_ok := TRUE;
    END;
    INSERT INTO test_results (name, passed) VALUES ('T10 CHECK constraint rejects score 101', v_ok);
END $$;

-- T11 email normalisation trigger
DO $$
DECLARE v_email TEXT;
BEGIN
    INSERT INTO students (student_number, first_name, last_name, sex, date_of_birth, email, department_id)
    VALUES ('TST-0000-001', 'Test', 'User', 'Female', DATE '2007-01-01', 'Test.User@School.Example',
            (SELECT id FROM departments LIMIT 1))
    RETURNING email INTO v_email;
    INSERT INTO test_results (name, passed) VALUES ('T11 trigger stores email in lower case', v_email = 'test.user@school.example');
END $$;

-- T12 unique constraint: duplicate student number
DO $$
DECLARE v_ok BOOLEAN := FALSE;
BEGIN
    BEGIN
        INSERT INTO students (student_number, first_name, last_name, sex, date_of_birth, email, department_id)
        VALUES ('STU-2026-001', 'Dup', 'Licate', 'Male', DATE '2007-01-01', 'dup@school.example',
                (SELECT id FROM departments LIMIT 1));
    EXCEPTION WHEN unique_violation THEN v_ok := TRUE;
    END;
    INSERT INTO test_results (name, passed) VALUES ('T12 UNIQUE rejects a duplicate student number', v_ok);
END $$;

-- T13 foreign key RESTRICT: cannot delete a student who has enrolments
DO $$
DECLARE v_ok BOOLEAN := FALSE;
BEGIN
    BEGIN
        DELETE FROM students WHERE student_number = 'STU-2026-001';
    EXCEPTION WHEN foreign_key_violation THEN v_ok := TRUE;
    END;
    INSERT INTO test_results (name, passed) VALUES ('T13 FOREIGN KEY blocks deleting a student with enrolments', v_ok);
END $$;

-- T14 procedure sp_enroll_student works, and a duplicate is refused
DO $$
DECLARE
    v_student INTEGER := (SELECT id FROM students WHERE student_number = 'STU-2026-012');
    v_course  INTEGER := (SELECT id FROM courses WHERE code = 'CS101');
    v_ok      BOOLEAN := FALSE;
    v_enrolled BOOLEAN;
BEGIN
    CALL sp_enroll_student(v_student, v_course);
    v_enrolled := EXISTS (SELECT 1 FROM enrollments WHERE student_id = v_student AND course_id = v_course AND status = 'Enrolled');
    BEGIN
        CALL sp_enroll_student(v_student, v_course);
    EXCEPTION WHEN raise_exception THEN v_ok := TRUE;
    END;
    INSERT INTO test_results (name, passed) VALUES ('T14 sp_enroll_student enrols once and refuses a duplicate', v_enrolled AND v_ok);
END $$;

-- T15 transfer is all-or-nothing: target full -> the old enrolment is kept
DO $$
DECLARE
    v_student INTEGER := (SELECT id FROM students WHERE student_number = 'STU-2026-001');
    v_ok      BOOLEAN := FALSE;
BEGIN
    BEGIN
        CALL sp_transfer_student(v_student, (SELECT id FROM courses WHERE code = 'ENG101'),
                                            (SELECT id FROM courses WHERE code = 'CS499'));
    EXCEPTION WHEN raise_exception THEN v_ok := TRUE;
    END;
    INSERT INTO test_results (name, passed) VALUES
    ('T15 failed transfer is rolled back (ENG101 stays Enrolled)',
     v_ok AND EXISTS (SELECT 1 FROM enrollments e JOIN courses c ON c.id = e.course_id
                      WHERE e.student_id = v_student AND c.code = 'ENG101' AND e.status = 'Enrolled'));
END $$;

-- T16 transfer succeeds when the target has space
DO $$
DECLARE v_student INTEGER := (SELECT id FROM students WHERE student_number = 'STU-2026-012');
BEGIN
    CALL sp_transfer_student(v_student, (SELECT id FROM courses WHERE code = 'BUS101'),
                                        (SELECT id FROM courses WHERE code = 'CS102'));
    INSERT INTO test_results (name, passed) VALUES
    ('T16 successful transfer: BUS101 Dropped, CS102 Enrolled',
     (SELECT status FROM enrollments WHERE student_id = v_student AND course_id = (SELECT id FROM courses WHERE code = 'BUS101')) = 'Dropped'
     AND (SELECT status FROM enrollments WHERE student_id = v_student AND course_id = (SELECT id FROM courses WHERE code = 'CS102')) = 'Enrolled');
END $$;

-- T17 sp_record_score inserts, then updates the same score
DO $$
DECLARE v_enr INTEGER := (SELECT e.id FROM enrollments e JOIN students s ON s.id = e.student_id
                          JOIN courses c ON c.id = e.course_id
                          WHERE s.student_number = 'STU-2026-004' AND c.code = 'CS101');
BEGIN
    CALL sp_record_score(v_enr, 'Exam', 66);
    CALL sp_record_score(v_enr, 'Exam', 70);
    INSERT INTO test_results (name, passed) VALUES
    ('T17 sp_record_score upserts (one Exam row, score 70)',
     (SELECT COUNT(*) FROM assessments WHERE enrollment_id = v_enr AND assessment_type = 'Exam') = 1
     AND (SELECT score FROM assessments WHERE enrollment_id = v_enr AND assessment_type = 'Exam') = 70);
END $$;

-- T18 audit + updated_at triggers
DO $$
DECLARE v_id INTEGER := (SELECT id FROM students WHERE student_number = 'STU-2026-002');
BEGIN
    UPDATE students SET year_level = 3 WHERE id = v_id;
    INSERT INTO test_results (name, passed) VALUES
    ('T18 audit_log records the UPDATE and updated_at moves forward',
     EXISTS (SELECT 1 FROM audit_log WHERE table_name = 'students' AND action = 'UPDATE' AND row_id = v_id)
     AND (SELECT updated_at >= created_at FROM students WHERE id = v_id));
END $$;

-- T19 transaction: ROLLBACK to a savepoint undoes only the later change
DO $$
DECLARE v_cap INTEGER;
BEGIN
    UPDATE courses SET capacity = 35 WHERE code = 'CS102';
    BEGIN
        UPDATE courses SET capacity = 1 WHERE code = 'CS102';
        RAISE EXCEPTION 'force rollback of this sub-block';
    EXCEPTION WHEN raise_exception THEN NULL;
    END;
    SELECT capacity INTO v_cap FROM courses WHERE code = 'CS102';
    INSERT INTO test_results (name, passed) VALUES ('T19 sub-transaction rollback keeps earlier change (capacity 35)', v_cap = 35);
END $$;

-- T20 every index we rely on exists
DO $$ BEGIN
    INSERT INTO test_results (name, passed)
    SELECT 'T20 all 9 named indexes exist', COUNT(*) = 9
    FROM pg_indexes WHERE schemaname = current_schema() AND indexname IN
    ('idx_students_department','idx_students_name_search','idx_teachers_department','idx_courses_department',
     'idx_courses_teacher','idx_enrollments_student','idx_enrollments_course','idx_enrollments_active','idx_audit_table_row');
END $$;

-- @@RESULTS@@
SELECT id AS num, CASE WHEN passed THEN 'PASS' ELSE 'FAIL' END AS result, name FROM test_results ORDER BY id;
-- @@END@@
ROLLBACK;
