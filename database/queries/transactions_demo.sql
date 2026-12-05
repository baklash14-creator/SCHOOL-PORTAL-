-- =====================================================================
-- Transactions demo (Task 4): BEGIN / COMMIT / ROLLBACK / SAVEPOINT
-- Run each block as ONE script (select the block, then F5 in pgAdmin, or paste into psql).
-- Every block leaves the sample data as it found it, except block 1 (a real COMMIT).
-- Uses the sample data in 07_seed.sql.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. COMMIT - several changes are saved together.
--    Enrol STU-2026-005 in CS101 and record her first score, as one unit.
-- ---------------------------------------------------------------------
BEGIN;
CALL sp_enroll_student((SELECT id FROM students WHERE student_number = 'STU-2026-005'),
                       (SELECT id FROM courses  WHERE code = 'CS101'));
CALL sp_record_score((SELECT e.id FROM enrollments e
                      JOIN students s ON s.id = e.student_id
                      JOIN courses  c ON c.id = e.course_id
                      WHERE s.student_number = 'STU-2026-005' AND c.code = 'CS101'),
                     'Assignment', 75);
COMMIT;
SELECT student, course_code, status, final_mark
FROM v_student_results
WHERE student_number = 'STU-2026-005' AND course_code = 'CS101';

-- ---------------------------------------------------------------------
-- 2. ROLLBACK - a mistake is undone, nothing is saved.
-- ---------------------------------------------------------------------
SELECT COUNT(*) AS scores_before FROM assessments;
BEGIN;
DELETE FROM assessments;                                            -- oops!
SELECT COUNT(*) AS scores_inside_transaction FROM assessments;      -- 0
ROLLBACK;
SELECT COUNT(*) AS scores_after_rollback FROM assessments;          -- same as scores_before

-- ---------------------------------------------------------------------
-- 3. SAVEPOINT - undo only part of the work.
-- ---------------------------------------------------------------------
BEGIN;
UPDATE courses SET capacity = 35 WHERE code = 'CS102';
SAVEPOINT before_risky_change;
UPDATE courses SET capacity = 1 WHERE code = 'CS102';
SELECT code, capacity FROM courses WHERE code = 'CS102';            -- 1
ROLLBACK TO SAVEPOINT before_risky_change;                          -- undo only the second UPDATE
SELECT code, capacity FROM courses WHERE code = 'CS102';            -- 35
ROLLBACK;                                                           -- (use COMMIT to keep 35)

-- ---------------------------------------------------------------------
-- 4a. All-or-nothing TRANSFER that works.
--     Move STU-2026-001 from ENG101 to BUS101, look, then undo the demo.
-- ---------------------------------------------------------------------
BEGIN;
CALL sp_transfer_student((SELECT id FROM students WHERE student_number = 'STU-2026-001'),
                         (SELECT id FROM courses  WHERE code = 'ENG101'),
                         (SELECT id FROM courses  WHERE code = 'BUS101'));
SELECT course_code, status FROM v_enrollment_details
WHERE student_number = 'STU-2026-001' AND course_code IN ('ENG101', 'BUS101');
ROLLBACK;

-- 4b. All-or-nothing TRANSFER that fails.
--     CS499 is full, so the procedure raises an error. The drop of ENG101 is undone
--     too, so the student keeps the ENG101 seat. In psql the transaction is now
--     "aborted"; ROLLBACK ends it.
BEGIN;
CALL sp_transfer_student((SELECT id FROM students WHERE student_number = 'STU-2026-001'),
                         (SELECT id FROM courses  WHERE code = 'ENG101'),
                         (SELECT id FROM courses  WHERE code = 'CS499'));   -- ERROR: Course CS499 is full
ROLLBACK;
SELECT course_code, status FROM v_enrollment_details
WHERE student_number = 'STU-2026-001' AND course_code = 'ENG101';    -- still Enrolled

-- ---------------------------------------------------------------------
-- 5. End of term: close a course, check it, then undo.
-- ---------------------------------------------------------------------
BEGIN;
CALL sp_close_course((SELECT id FROM courses WHERE code = 'CS101'));
SELECT status, COUNT(*) FROM v_enrollment_details WHERE course_code = 'CS101' GROUP BY status;
ROLLBACK;

-- ---------------------------------------------------------------------
-- 6. Triggers and transactions together: the audit rows are rolled back too.
-- ---------------------------------------------------------------------
SELECT COUNT(*) AS audit_before FROM audit_log;
BEGIN;
UPDATE students SET year_level = 3 WHERE student_number = 'STU-2026-008';
SELECT COUNT(*) AS audit_inside FROM audit_log;                      -- one more row
ROLLBACK;
SELECT COUNT(*) AS audit_after FROM audit_log;                       -- same as audit_before

-- ---------------------------------------------------------------------
-- 7. Handling errors inside a block (each iteration is its own mini-transaction).
--    CS499 is full, so every attempt is rejected, but the loop carries on.
-- ---------------------------------------------------------------------
DO $$
DECLARE
    r RECORD;
BEGIN
    FOR r IN SELECT id, student_number FROM students
             WHERE student_number IN ('STU-2026-001', 'STU-2026-002', 'STU-2026-003') LOOP
        BEGIN
            CALL sp_enroll_student(r.id, (SELECT id FROM courses WHERE code = 'CS499'));
            RAISE NOTICE '% enrolled', r.student_number;
        EXCEPTION WHEN OTHERS THEN
            RAISE NOTICE '% rejected: %', r.student_number, SQLERRM;
        END;
    END LOOP;
END $$;

-- ---------------------------------------------------------------------
-- 8. Two sessions: isolation and locking (open two Query Tool tabs).
--    Session A:
--        BEGIN;
--        UPDATE students SET phone = '+232 76 000000' WHERE student_number = 'STU-2026-001';
--        -- do not commit yet
--    Session B:
--        SELECT phone FROM students WHERE student_number = 'STU-2026-001';  -- still the OLD phone
--        UPDATE students SET phone = '+232 77 111111' WHERE student_number = 'STU-2026-001';  -- WAITS
--    Session A:
--        ROLLBACK;     -- (or COMMIT) - Session B's UPDATE now finishes
--    This is how PostgreSQL stops two users from overwriting each other, and the same
--    row lock (FOR UPDATE in fn_check_capacity) stops two people taking the last seat.
-- ---------------------------------------------------------------------
