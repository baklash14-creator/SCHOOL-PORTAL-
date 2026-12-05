-- SQL queries used in the project (Task 3). Run them one at a time in psql or pgAdmin.

-- 1. All students with their department
SELECT s.student_number, s.first_name, s.last_name, d.name AS department, s.year_level
FROM students s JOIN departments d ON d.id = s.department_id
ORDER BY s.last_name;

-- 2. Search students by name (uses idx_students_name_search)
SELECT student_number, first_name, last_name FROM students
WHERE lower(last_name) LIKE 'k%' ORDER BY last_name;

-- 3. Courses and their teachers (LEFT JOIN keeps courses with no teacher)
SELECT c.code, c.title, COALESCE(t.first_name || ' ' || t.last_name, 'Unassigned') AS teacher
FROM courses c LEFT JOIN teachers t ON t.id = c.teacher_id ORDER BY c.code;

-- 4. Who is enrolled in CS101 (view)
SELECT student_number, student, status FROM v_enrollment_details
WHERE course_code = 'CS101' ORDER BY student;

-- 5. Number of students per course (aggregate + GROUP BY)
SELECT c.code, COUNT(*) AS students
FROM enrollments e JOIN courses c ON c.id = e.course_id
WHERE e.status = 'Enrolled' GROUP BY c.code ORDER BY students DESC;

-- 6. Courses with more than 5 current students (HAVING)
SELECT c.code, COUNT(*) AS students
FROM enrollments e JOIN courses c ON c.id = e.course_id
WHERE e.status = 'Enrolled' GROUP BY c.code HAVING COUNT(*) > 5;

-- 7. Course summary with seats left and average mark (view)
SELECT code, title, teacher, enrolled, capacity, seats_left, average_mark FROM v_course_summary ORDER BY code;

-- 8. Final marks and letter grades (view calling functions)
SELECT student, course_code, final_mark, letter_grade FROM v_student_results
WHERE final_mark IS NOT NULL ORDER BY student, course_code;

-- 9. Top 5 students by GPA
SELECT student, department, gpa FROM v_student_gpa WHERE gpa IS NOT NULL ORDER BY gpa DESC LIMIT 5;

-- 10. Transcript for one student (table function)
SELECT * FROM fn_get_transcript((SELECT id FROM students WHERE student_number = 'STU-2026-001'));

-- 11. Students enrolled in no course (NOT EXISTS subquery)
SELECT s.student_number, s.first_name, s.last_name FROM students s
WHERE NOT EXISTS (SELECT 1 FROM enrollments e WHERE e.student_id = s.id AND e.status = 'Enrolled');

-- 12. Students scoring above the average of their course (correlated subquery)
SELECT student, course_code, final_mark FROM v_student_results r
WHERE final_mark > (SELECT AVG(final_mark) FROM v_student_results WHERE course_code = r.course_code)
ORDER BY course_code, final_mark DESC;

-- 13. Pass / fail counts per course (CASE)
SELECT course_code,
       COUNT(*) FILTER (WHERE final_mark >= 50) AS passed,
       COUNT(*) FILTER (WHERE final_mark <  50) AS failed
FROM v_student_results WHERE final_mark IS NOT NULL GROUP BY course_code ORDER BY course_code;

-- 14. INSERT, UPDATE, DELETE (wrapped so you can undo them)
BEGIN;
INSERT INTO departments (name) VALUES ('Science');
UPDATE departments SET name = 'Natural Science' WHERE name = 'Science';
DELETE FROM departments WHERE name = 'Natural Science';
ROLLBACK;

-- 15. Stored procedures
CALL sp_enroll_student((SELECT id FROM students WHERE student_number = 'STU-2026-007'),
                       (SELECT id FROM courses  WHERE code = 'MTH101'));
CALL sp_record_score((SELECT e.id FROM enrollments e
                      JOIN students s ON s.id = e.student_id JOIN courses c ON c.id = e.course_id
                      WHERE s.student_number = 'STU-2026-004' AND c.code = 'CS101'),
                     'Exam', 66);

-- 16. Audit trail (filled by triggers)
SELECT changed_at, table_name, action, row_id FROM audit_log ORDER BY id DESC LIMIT 10;

-- 17. Show which indexes the planner uses
EXPLAIN SELECT * FROM enrollments WHERE course_id = 1 AND status = 'Enrolled';
