-- Indexes: foreign keys used in joins, search columns, and one partial index.
CREATE INDEX IF NOT EXISTS idx_students_department  ON students (department_id);
CREATE INDEX IF NOT EXISTS idx_students_name_search ON students (lower(last_name), lower(first_name));
CREATE INDEX IF NOT EXISTS idx_teachers_department  ON teachers (department_id);
CREATE INDEX IF NOT EXISTS idx_courses_department   ON courses (department_id);
CREATE INDEX IF NOT EXISTS idx_courses_teacher      ON courses (teacher_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_student  ON enrollments (student_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_course   ON enrollments (course_id);
-- Partial index: capacity checks and class lists only look at current enrolments.
CREATE INDEX IF NOT EXISTS idx_enrollments_active   ON enrollments (course_id) WHERE status = 'Enrolled';
CREATE INDEX IF NOT EXISTS idx_audit_table_row      ON audit_log (table_name, row_id);
-- (assessments already has an index through uq_enrollment_assessment.)
