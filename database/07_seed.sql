-- Sample data for demonstration (fictional people). Safe to run more than once.
-- Loaded BEFORE the triggers so the audit log starts empty. The NOT EXISTS filters keep
-- re-runs harmless (BEFORE triggers fire even for rows that ON CONFLICT would skip).

INSERT INTO departments (name) VALUES
    ('Computer Science'), ('Mathematics'), ('Business Administration'), ('Languages and Communication')
ON CONFLICT DO NOTHING;

INSERT INTO teachers (title, first_name, last_name, email, phone, department_id)
SELECT v.title, v.fn, v.ln, v.email, v.phone, d.id
FROM (VALUES
    ('Mr.',  'Alpha',   'Conteh',  'alpha.conteh@school.example',   '+232 76 100001', 'Computer Science'),
    ('Mrs.', 'Kadiatu', 'Fofanah', 'kadiatu.fofanah@school.example','+232 77 100002', 'Computer Science'),
    ('Dr.',  'Sorie',   'Bah',     'sorie.bah@school.example',      '+232 78 100003', 'Mathematics'),
    ('Ms.',  'Rugiatu', 'Kallon',  'rugiatu.kallon@school.example', '+232 79 100004', 'Languages and Communication')
) AS v(title, fn, ln, email, phone, dept)
JOIN departments d ON d.name = v.dept
WHERE TRUE
ON CONFLICT DO NOTHING;

INSERT INTO students (student_number, first_name, last_name, sex, date_of_birth, email, phone, department_id, year_level)
SELECT v.sn, v.fn, v.ln, v.sex, v.dob::DATE, v.email, v.phone, d.id, v.yr
FROM (VALUES
    ('STU-2026-001', 'Aminata',  'Kamara',   'Female', '2007-03-14', 'aminata.kamara@school.example',  '+232 76 200001', 'Computer Science',          1),
    ('STU-2026-002', 'Mohamed',  'Sesay',    'Male',   '2006-11-02', 'mohamed.sesay@school.example',   '+232 77 200002', 'Computer Science',          1),
    ('STU-2026-003', 'Fatmata',  'Conteh',   'Female', '2007-06-21', 'fatmata.conteh@school.example',  '+232 78 200003', 'Computer Science',          1),
    ('STU-2026-004', 'Ibrahim',  'Bangura',  'Male',   '2006-01-30', 'ibrahim.bangura@school.example', '+232 79 200004', 'Mathematics',               2),
    ('STU-2026-005', 'Mariama',  'Jalloh',   'Female', '2007-09-09', 'mariama.jalloh@school.example',  '+232 76 200005', 'Business Administration',   1),
    ('STU-2026-006', 'Abdul',    'Koroma',   'Male',   '2005-12-12', 'abdul.koroma@school.example',    '+232 77 200006', 'Business Administration',   2),
    ('STU-2026-007', 'Isatu',    'Turay',    'Female', '2006-04-18', 'isatu.turay@school.example',     '+232 78 200007', 'Computer Science',          1),
    ('STU-2026-008', 'Samuel',   'Kargbo',   'Male',   '2007-02-25', 'samuel.kargbo@school.example',   '+232 79 200008', 'Mathematics',               1),
    ('STU-2026-009', 'Hawa',     'Mansaray', 'Female', '2003-08-05', 'hawa.mansaray@school.example',   '+232 76 200009', 'Computer Science',          4),
    ('STU-2026-010', 'Alusine',  'Barrie',   'Male',   '2003-05-27', 'alusine.barrie@school.example',  '+232 77 200010', 'Computer Science',          4),
    ('STU-2026-011', 'Zainab',   'Dumbuya','Female','2004-01-15', 'zainab.dumbuya@school.example','+232 78 200011', 'Computer Science',          4),
    ('STU-2026-012', 'Joseph',   'Kanu',     'Male',   '2006-07-07', 'joseph.kanu@school.example',     '+232 79 200012', 'Languages and Communication',2)
) AS v(sn, fn, ln, sex, dob, email, phone, dept, yr)
JOIN departments d ON d.name = v.dept
WHERE TRUE
ON CONFLICT DO NOTHING;

INSERT INTO courses (code, title, course_type, credit_hours, capacity, department_id, teacher_id)
SELECT v.code, v.title, v.ctype, v.credits, v.capacity, d.id, t.id
FROM (VALUES
    ('CS101',  'Introduction to Programming', 'practical', 4, 30, 'Computer Science',            'alpha.conteh@school.example'),
    ('CS102',  'Computer Fundamentals',       'theory',    3, 30, 'Computer Science',            'kadiatu.fofanah@school.example'),
    ('MTH101', 'Mathematics I',               'theory',    3, 40, 'Mathematics',                 'sorie.bah@school.example'),
    ('ENG101', 'English Communication',       'theory',    2, 40, 'Languages and Communication', 'rugiatu.kallon@school.example'),
    ('BUS101', 'Principles of Business',      'theory',    3, 35, 'Business Administration',     NULL),
    ('CS499',  'Final Year Capstone',         'capstone',  6,  3, 'Computer Science',            'kadiatu.fofanah@school.example')
) AS v(code, title, ctype, credits, capacity, dept, teacher_email)
JOIN departments d ON d.name = v.dept
LEFT JOIN teachers t ON t.email = v.teacher_email
WHERE TRUE
ON CONFLICT DO NOTHING;

INSERT INTO enrollments (student_id, course_id, status)
SELECT s.id, c.id, v.status
FROM (VALUES
    ('STU-2026-001','CS101','Enrolled'), ('STU-2026-001','CS102','Enrolled'),
    ('STU-2026-001','MTH101','Enrolled'), ('STU-2026-001','ENG101','Enrolled'),
    ('STU-2026-002','CS101','Enrolled'), ('STU-2026-002','CS102','Enrolled'), ('STU-2026-002','MTH101','Enrolled'),
    ('STU-2026-003','CS101','Enrolled'), ('STU-2026-003','MTH101','Enrolled'),
    ('STU-2026-003','ENG101','Enrolled'), ('STU-2026-003','BUS101','Enrolled'),
    ('STU-2026-004','CS101','Enrolled'), ('STU-2026-004','CS102','Enrolled'), ('STU-2026-004','ENG101','Enrolled'),
    ('STU-2026-005','CS102','Enrolled'), ('STU-2026-005','MTH101','Enrolled'), ('STU-2026-005','BUS101','Enrolled'),
    ('STU-2026-006','CS101','Enrolled'), ('STU-2026-006','BUS101','Enrolled'), ('STU-2026-006','ENG101','Enrolled'),
    ('STU-2026-007','CS101','Enrolled'), ('STU-2026-007','CS102','Dropped'),
    ('STU-2026-008','MTH101','Enrolled'), ('STU-2026-008','ENG101','Enrolled'), ('STU-2026-008','BUS101','Enrolled'),
    ('STU-2026-009','CS101','Completed'), ('STU-2026-009','CS499','Enrolled'),
    ('STU-2026-010','CS102','Completed'), ('STU-2026-010','CS499','Enrolled'),
    ('STU-2026-011','CS101','Completed'), ('STU-2026-011','CS499','Enrolled'),
    ('STU-2026-012','BUS101','Enrolled'), ('STU-2026-012','ENG101','Enrolled'), ('STU-2026-012','MTH101','Enrolled')
) AS v(sn, cc, status)
JOIN students s ON s.student_number = v.sn
JOIN courses c  ON c.code = v.cc
WHERE NOT EXISTS (SELECT 1 FROM enrollments x WHERE x.student_id = s.id AND x.course_id = c.id)
ON CONFLICT DO NOTHING;

-- Scores (each assessment type must exist in assessment_weights for the course type).
INSERT INTO assessments (enrollment_id, assessment_type, score)
SELECT e.id, v.atype, v.score
FROM (VALUES
    ('STU-2026-001','CS101','Assignment',78), ('STU-2026-001','CS101','Practical',85), ('STU-2026-001','CS101','Exam',72),
    ('STU-2026-002','CS101','Assignment',65), ('STU-2026-002','CS101','Practical',70), ('STU-2026-002','CS101','Exam',58),
    ('STU-2026-003','CS101','Assignment',90), ('STU-2026-003','CS101','Practical',88), ('STU-2026-003','CS101','Exam',84),
    ('STU-2026-004','CS101','Assignment',55), ('STU-2026-004','CS101','Practical',62),
    ('STU-2026-006','CS101','Assignment',48), ('STU-2026-006','CS101','Practical',52), ('STU-2026-006','CS101','Exam',45),
    ('STU-2026-001','CS102','Quiz',80), ('STU-2026-001','CS102','Assignment',75), ('STU-2026-001','CS102','Midterm',70),
    ('STU-2026-002','CS102','Quiz',60), ('STU-2026-002','CS102','Assignment',66), ('STU-2026-002','CS102','Midterm',58),
    ('STU-2026-004','CS102','Quiz',72), ('STU-2026-004','CS102','Assignment',68),
    ('STU-2026-005','CS102','Quiz',85), ('STU-2026-005','CS102','Assignment',90),
    ('STU-2026-005','CS102','Midterm',88), ('STU-2026-005','CS102','Exam',91),
    ('STU-2026-001','MTH101','Quiz',70), ('STU-2026-001','MTH101','Midterm',64),
    ('STU-2026-003','MTH101','Quiz',55), ('STU-2026-003','MTH101','Assignment',60), ('STU-2026-003','MTH101','Midterm',50),
    ('STU-2026-008','MTH101','Quiz',92), ('STU-2026-008','MTH101','Assignment',85),
    ('STU-2026-001','ENG101','Assignment',88), ('STU-2026-001','ENG101','Exam',79),
    ('STU-2026-004','ENG101','Assignment',70),
    ('STU-2026-012','ENG101','Quiz',66), ('STU-2026-012','ENG101','Assignment',71),
    ('STU-2026-005','BUS101','Quiz',77), ('STU-2026-005','BUS101','Assignment',80),
    ('STU-2026-006','BUS101','Quiz',61),
    ('STU-2026-009','CS499','Assignment',82), ('STU-2026-009','CS499','Practical',79), ('STU-2026-009','CS499','Project',85),
    ('STU-2026-010','CS499','Assignment',68), ('STU-2026-010','CS499','Practical',74)
) AS v(sn, cc, atype, score)
JOIN students s     ON s.student_number = v.sn
JOIN courses c      ON c.code = v.cc
JOIN enrollments e  ON e.student_id = s.id AND e.course_id = c.id
WHERE NOT EXISTS (SELECT 1 FROM assessments x WHERE x.enrollment_id = e.id AND x.assessment_type = v.atype)
ON CONFLICT DO NOTHING;
