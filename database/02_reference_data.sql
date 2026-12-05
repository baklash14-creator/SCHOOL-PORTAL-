-- Reference (lookup) data the application needs to work. Not sample data.
INSERT INTO course_types (code, description) VALUES
    ('theory',    'Theory course (written assessments)'),
    ('practical', 'Practical course (labs and exam)'),
    ('capstone',  'Capstone course (final project)')
ON CONFLICT DO NOTHING;

INSERT INTO assessment_types (code) VALUES
    ('Quiz'), ('Assignment'), ('Midterm'), ('Exam'), ('Practical'), ('Project')
ON CONFLICT DO NOTHING;

-- Weights per course type; each course type adds up to 100.
INSERT INTO assessment_weights (course_type, assessment_type, weight) VALUES
    ('theory',    'Quiz',       10),
    ('theory',    'Assignment', 20),
    ('theory',    'Midterm',    20),
    ('theory',    'Exam',       50),
    ('practical', 'Assignment', 20),
    ('practical', 'Practical',  50),
    ('practical', 'Exam',       30),
    ('capstone',  'Assignment', 10),
    ('capstone',  'Practical',  20),
    ('capstone',  'Project',    40),
    ('capstone',  'Exam',       30)
ON CONFLICT DO NOTHING;
