-- Role-Based Authentication (Admin, Teacher, Student)
-- Run after 08_triggers.sql (or automatically via python main.py --init-db)

CREATE TABLE IF NOT EXISTS portal_users (
    id            SERIAL PRIMARY KEY,
    username      VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(20)  NOT NULL CHECK (role IN ('Admin', 'Teacher', 'Student')),
    student_id    INTEGER      REFERENCES students(id) ON DELETE CASCADE,
    teacher_id    INTEGER      REFERENCES teachers(id) ON DELETE CASCADE,
    created_at    TIMESTAMP    NOT NULL DEFAULT NOW()
);

-- Seed default accounts (passwords hashed with SHA-256 + portal salt: 'admin123', 'teacher123', 'student123')
-- Admin account: username 'admin' | password 'admin123'
INSERT INTO portal_users (username, password_hash, role)
VALUES ('admin', '3f720aa6d66a456cb06119e384e72c1e5df4afc7c98b59b50696b14efc95ecc9', 'Admin')
ON CONFLICT (username) DO NOTHING;

-- Teacher accounts (username = teacher email, password = 'teacher123')
INSERT INTO portal_users (username, password_hash, role, teacher_id)
SELECT t.email, 'b022b0d6d64a8e95d4274025ee77b2cf911e1d16e8f810c46a72fc0ccfd10789', 'Teacher', t.id
FROM teachers t
ON CONFLICT (username) DO NOTHING;

-- Student accounts (username = student_number or email, password = 'student123')
INSERT INTO portal_users (username, password_hash, role, student_id)
SELECT s.student_number, 'fb8feb30348f3f71fcf2b6d3e9a964397082fdbdc6f35e27ebec505008768233', 'Student', s.id
FROM students s
ON CONFLICT (username) DO NOTHING;
