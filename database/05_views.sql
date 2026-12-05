-- Views: ready-made reports used by the GUI and by the presentation queries.

CREATE OR REPLACE VIEW v_enrollment_details AS
SELECT e.id AS enrollment_id,
       s.student_number,
       s.first_name || ' ' || s.last_name AS student,
       c.code  AS course_code,
       c.title AS course_title,
       COALESCE(t.title || ' ' || t.first_name || ' ' || t.last_name, 'Unassigned') AS teacher,
       e.enrolled_on,
       e.status
FROM enrollments e
JOIN students s     ON s.id = e.student_id
JOIN courses c      ON c.id = e.course_id
LEFT JOIN teachers t ON t.id = c.teacher_id;

CREATE OR REPLACE VIEW v_student_results AS
SELECT e.id AS enrollment_id,
       s.student_number,
       s.first_name || ' ' || s.last_name AS student,
       c.code  AS course_code,
       c.title AS course_title,
       c.credit_hours,
       e.status,
       f.mark AS final_mark,
       fn_letter_grade(f.mark) AS letter_grade
FROM enrollments e
JOIN students s ON s.id = e.student_id
JOIN courses c  ON c.id = e.course_id
CROSS JOIN LATERAL (SELECT fn_final_mark(e.id) AS mark) f;

CREATE OR REPLACE VIEW v_course_summary AS
SELECT c.id,
       c.code,
       c.title,
       c.course_type,
       COALESCE(t.title || ' ' || t.first_name || ' ' || t.last_name, 'Unassigned') AS teacher,
       c.capacity,
       COUNT(e.id) FILTER (WHERE e.status = 'Enrolled')                  AS enrolled,
       c.capacity - COUNT(e.id) FILTER (WHERE e.status = 'Enrolled')     AS seats_left,
       ROUND(AVG(fn_final_mark(e.id)) FILTER (WHERE e.status <> 'Dropped'), 2) AS average_mark
FROM courses c
LEFT JOIN teachers t    ON t.id = c.teacher_id
LEFT JOIN enrollments e ON e.course_id = c.id
GROUP BY c.id, t.id;

CREATE OR REPLACE VIEW v_student_gpa AS
SELECT s.id,
       s.student_number,
       s.first_name || ' ' || s.last_name AS student,
       d.name AS department,
       fn_student_gpa(s.id) AS gpa
FROM students s
JOIN departments d ON d.id = s.department_id;
