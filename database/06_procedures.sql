-- Stored procedures. A procedure runs inside the caller's transaction, so when it raises an
-- exception everything it changed is rolled back (all-or-nothing).

CREATE OR REPLACE PROCEDURE sp_enroll_student(p_student_id INTEGER, p_course_id INTEGER)
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM students WHERE id = p_student_id) THEN
        RAISE EXCEPTION 'Student % does not exist.', p_student_id;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM courses WHERE id = p_course_id) THEN
        RAISE EXCEPTION 'Course % does not exist.', p_course_id;
    END IF;
    IF EXISTS (SELECT 1 FROM enrollments
               WHERE student_id = p_student_id AND course_id = p_course_id AND status <> 'Dropped') THEN
        RAISE EXCEPTION 'Student % is already enrolled in course %.', p_student_id, p_course_id;
    END IF;

    -- New enrolment, or re-enrol a student who had dropped the course.
    -- (trg_check_capacity refuses the change when the course is full.)
    INSERT INTO enrollments (student_id, course_id, status)
    VALUES (p_student_id, p_course_id, 'Enrolled')
    ON CONFLICT (student_id, course_id)
    DO UPDATE SET status = 'Enrolled', enrolled_on = CURRENT_DATE;
END $$;

-- Move a student from one course to another: drop the old one and enrol in the new one.
-- If the new course is full, the exception undoes the drop as well.
CREATE OR REPLACE PROCEDURE sp_transfer_student(p_student_id INTEGER, p_from_course INTEGER, p_to_course INTEGER)
LANGUAGE plpgsql AS $$
BEGIN
    IF p_from_course = p_to_course THEN
        RAISE EXCEPTION 'Choose two different courses.';
    END IF;

    UPDATE enrollments SET status = 'Dropped'
    WHERE student_id = p_student_id AND course_id = p_from_course AND status = 'Enrolled';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Student % is not currently enrolled in course %.', p_student_id, p_from_course;
    END IF;

    CALL sp_enroll_student(p_student_id, p_to_course);
END $$;

-- Record or correct one score (insert, or update when the score already exists).
CREATE OR REPLACE PROCEDURE sp_record_score(p_enrollment_id INTEGER, p_type VARCHAR, p_score NUMERIC,
                                            p_date DATE DEFAULT CURRENT_DATE)
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO assessments (enrollment_id, assessment_type, score, assessed_on)
    VALUES (p_enrollment_id, p_type, p_score, p_date)
    ON CONFLICT (enrollment_id, assessment_type)
    DO UPDATE SET score = EXCLUDED.score, assessed_on = EXCLUDED.assessed_on;
END $$;

-- End of term: mark every current enrolment of a course as completed.
CREATE OR REPLACE PROCEDURE sp_close_course(p_course_id INTEGER)
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE enrollments SET status = 'Completed'
    WHERE course_id = p_course_id AND status = 'Enrolled';
END $$;
