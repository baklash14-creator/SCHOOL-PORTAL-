-- Triggers: business rules enforced by the database itself, whichever program writes to it.

-- 1. Keep updated_at current ------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_touch_updated_at() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END $$;

-- 2. Store emails in lower case ---------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_normalize_email() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.email := lower(btrim(NEW.email));
    RETURN NEW;
END $$;

-- 3. A course cannot take more students than its capacity --------------------------------
CREATE OR REPLACE FUNCTION fn_check_capacity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_capacity INTEGER;
    v_code     TEXT;
    v_count    INTEGER;
BEGIN
    IF NEW.status = 'Enrolled' THEN
        -- FOR UPDATE locks the course row so two simultaneous enrolments cannot both take the last seat.
        SELECT capacity, code INTO v_capacity, v_code FROM courses WHERE id = NEW.course_id FOR UPDATE;
        SELECT COUNT(*) INTO v_count FROM enrollments
        WHERE course_id = NEW.course_id AND status = 'Enrolled' AND id <> NEW.id;
        IF v_count >= v_capacity THEN
            RAISE EXCEPTION 'Course % is full (capacity %).', v_code, v_capacity;
        END IF;
    END IF;
    RETURN NEW;
END $$;

-- 4. Scores must fit the course type and an active enrolment ------------------------------
CREATE OR REPLACE FUNCTION fn_check_assessment() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    v_type   TEXT;
    v_status TEXT;
BEGIN
    SELECT c.course_type, e.status INTO v_type, v_status
    FROM enrollments e JOIN courses c ON c.id = e.course_id
    WHERE e.id = NEW.enrollment_id;

    IF v_status = 'Dropped' THEN
        RAISE EXCEPTION 'Cannot record a score for a dropped enrolment.';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM assessment_weights
                   WHERE course_type = v_type AND assessment_type = NEW.assessment_type) THEN
        RAISE EXCEPTION '% is not an assessment type for % courses.', NEW.assessment_type, v_type;
    END IF;
    IF NEW.assessed_on > CURRENT_DATE THEN
        RAISE EXCEPTION 'The assessment date cannot be in the future.';
    END IF;
    RETURN NEW;
END $$;

-- 5. Audit trail: who changed what, and when ----------------------------------------------
CREATE OR REPLACE FUNCTION fn_audit() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        INSERT INTO audit_log (table_name, action, row_id, details)
        VALUES (TG_TABLE_NAME, TG_OP, OLD.id, to_jsonb(OLD));
        RETURN OLD;
    END IF;
    INSERT INTO audit_log (table_name, action, row_id, details)
    VALUES (TG_TABLE_NAME, TG_OP, NEW.id, to_jsonb(NEW));
    RETURN NEW;
END $$;

-- Attach the triggers (dropped first so this file can be re-run).
DROP TRIGGER IF EXISTS trg_students_touch  ON students;
DROP TRIGGER IF EXISTS trg_teachers_touch  ON teachers;
DROP TRIGGER IF EXISTS trg_courses_touch   ON courses;
CREATE TRIGGER trg_students_touch BEFORE UPDATE ON students FOR EACH ROW EXECUTE FUNCTION fn_touch_updated_at();
CREATE TRIGGER trg_teachers_touch BEFORE UPDATE ON teachers FOR EACH ROW EXECUTE FUNCTION fn_touch_updated_at();
CREATE TRIGGER trg_courses_touch  BEFORE UPDATE ON courses  FOR EACH ROW EXECUTE FUNCTION fn_touch_updated_at();

DROP TRIGGER IF EXISTS trg_students_email ON students;
DROP TRIGGER IF EXISTS trg_teachers_email ON teachers;
CREATE TRIGGER trg_students_email BEFORE INSERT OR UPDATE ON students FOR EACH ROW EXECUTE FUNCTION fn_normalize_email();
CREATE TRIGGER trg_teachers_email BEFORE INSERT OR UPDATE ON teachers FOR EACH ROW EXECUTE FUNCTION fn_normalize_email();

DROP TRIGGER IF EXISTS trg_enrollments_capacity ON enrollments;
CREATE TRIGGER trg_enrollments_capacity
    BEFORE INSERT OR UPDATE OF status, course_id ON enrollments
    FOR EACH ROW EXECUTE FUNCTION fn_check_capacity();

DROP TRIGGER IF EXISTS trg_assessments_check ON assessments;
CREATE TRIGGER trg_assessments_check
    BEFORE INSERT OR UPDATE ON assessments
    FOR EACH ROW EXECUTE FUNCTION fn_check_assessment();

DROP TRIGGER IF EXISTS trg_audit_students    ON students;
DROP TRIGGER IF EXISTS trg_audit_teachers    ON teachers;
DROP TRIGGER IF EXISTS trg_audit_courses     ON courses;
DROP TRIGGER IF EXISTS trg_audit_enrollments ON enrollments;
DROP TRIGGER IF EXISTS trg_audit_assessments ON assessments;
CREATE TRIGGER trg_audit_students    AFTER INSERT OR UPDATE OR DELETE ON students    FOR EACH ROW EXECUTE FUNCTION fn_audit();
CREATE TRIGGER trg_audit_teachers    AFTER INSERT OR UPDATE OR DELETE ON teachers    FOR EACH ROW EXECUTE FUNCTION fn_audit();
CREATE TRIGGER trg_audit_courses     AFTER INSERT OR UPDATE OR DELETE ON courses     FOR EACH ROW EXECUTE FUNCTION fn_audit();
CREATE TRIGGER trg_audit_enrollments AFTER INSERT OR UPDATE OR DELETE ON enrollments FOR EACH ROW EXECUTE FUNCTION fn_audit();
CREATE TRIGGER trg_audit_assessments AFTER INSERT OR UPDATE OR DELETE ON assessments FOR EACH ROW EXECUTE FUNCTION fn_audit();
