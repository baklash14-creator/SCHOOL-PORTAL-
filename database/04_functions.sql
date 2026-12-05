-- Functions. Order matters: each one only uses functions defined above it.

CREATE OR REPLACE FUNCTION fn_letter_grade(p_mark NUMERIC) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE
        WHEN p_mark IS NULL THEN NULL
        WHEN p_mark >= 80 THEN 'A'
        WHEN p_mark >= 70 THEN 'B'
        WHEN p_mark >= 60 THEN 'C'
        WHEN p_mark >= 50 THEN 'D'
        ELSE 'F'
    END
$$;

CREATE OR REPLACE FUNCTION fn_grade_points(p_mark NUMERIC) RETURNS NUMERIC
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE
        WHEN p_mark IS NULL THEN NULL
        WHEN p_mark >= 80 THEN 4
        WHEN p_mark >= 70 THEN 3
        WHEN p_mark >= 60 THEN 2
        WHEN p_mark >= 50 THEN 1
        ELSE 0
    END::NUMERIC
$$;

-- Weighted average of the scores recorded so far for one enrolment.
CREATE OR REPLACE FUNCTION fn_final_mark(p_enrollment_id INTEGER) RETURNS NUMERIC
LANGUAGE sql STABLE AS $$
    SELECT ROUND(SUM(a.score * w.weight) / NULLIF(SUM(w.weight), 0), 2)
    FROM assessments a
    JOIN enrollments e         ON e.id = a.enrollment_id
    JOIN courses c             ON c.id = e.course_id
    JOIN assessment_weights w  ON w.course_type = c.course_type
                              AND w.assessment_type = a.assessment_type
    WHERE a.enrollment_id = p_enrollment_id
$$;

-- Credit-weighted grade point average (dropped courses and unmarked courses are ignored).
CREATE OR REPLACE FUNCTION fn_student_gpa(p_student_id INTEGER) RETURNS NUMERIC
LANGUAGE sql STABLE AS $$
    SELECT ROUND(SUM(fn_grade_points(f.mark) * c.credit_hours) / NULLIF(SUM(c.credit_hours), 0), 2)
    FROM enrollments e
    JOIN courses c ON c.id = e.course_id
    CROSS JOIN LATERAL (SELECT fn_final_mark(e.id) AS mark) f
    WHERE e.student_id = p_student_id
      AND e.status <> 'Dropped'
      AND f.mark IS NOT NULL
$$;

CREATE OR REPLACE FUNCTION fn_get_transcript(p_student_id INTEGER)
RETURNS TABLE (course_code TEXT, course_title TEXT, credit_hours INTEGER,
               status TEXT, final_mark NUMERIC, letter_grade TEXT)
LANGUAGE sql STABLE AS $$
    SELECT c.code::TEXT, c.title::TEXT, c.credit_hours::INTEGER, e.status::TEXT,
           f.mark, fn_letter_grade(f.mark)
    FROM enrollments e
    JOIN courses c ON c.id = e.course_id
    CROSS JOIN LATERAL (SELECT fn_final_mark(e.id) AS mark) f
    WHERE e.student_id = p_student_id
    ORDER BY c.code
$$;
