-- School Portal: schema (PostgreSQL 12+). Safe to run more than once.
-- Normalised to 3NF:
--   * course types, assessment types and their weights are lookup tables (no repeating groups),
--   * every non-key column depends only on its table's key,
--   * a student's results are never stored: they are derived by fn_final_mark().

CREATE TABLE IF NOT EXISTS departments (
    id   SERIAL PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS course_types (
    code        VARCHAR(20) PRIMARY KEY,
    description VARCHAR(80) NOT NULL
);

CREATE TABLE IF NOT EXISTS assessment_types (
    code VARCHAR(20) PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS assessment_weights (
    course_type     VARCHAR(20) NOT NULL REFERENCES course_types(code)     ON DELETE CASCADE,
    assessment_type VARCHAR(20) NOT NULL REFERENCES assessment_types(code) ON DELETE RESTRICT,
    weight          SMALLINT    NOT NULL CHECK (weight BETWEEN 1 AND 100),
    PRIMARY KEY (course_type, assessment_type)
);

CREATE TABLE IF NOT EXISTS students (
    id             SERIAL PRIMARY KEY,
    student_number VARCHAR(20)  NOT NULL UNIQUE,
    first_name     VARCHAR(60)  NOT NULL,
    last_name      VARCHAR(60)  NOT NULL,
    sex            VARCHAR(10)  NOT NULL CHECK (sex IN ('Female', 'Male')),
    date_of_birth  DATE         NOT NULL CHECK (date_of_birth > DATE '1900-01-01'),
    email          VARCHAR(120) NOT NULL UNIQUE CHECK (email ~* '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    phone          VARCHAR(30)  NOT NULL DEFAULT '',
    department_id  INTEGER      NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    year_level     SMALLINT     NOT NULL DEFAULT 1 CHECK (year_level BETWEEN 1 AND 6),
    created_at     TIMESTAMP    NOT NULL DEFAULT NOW(),
    updated_at     TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS teachers (
    id            SERIAL PRIMARY KEY,
    title         VARCHAR(10)  NOT NULL CHECK (title IN ('Mr.', 'Mrs.', 'Ms.', 'Dr.', 'Prof.')),
    first_name    VARCHAR(60)  NOT NULL,
    last_name     VARCHAR(60)  NOT NULL,
    email         VARCHAR(120) NOT NULL UNIQUE CHECK (email ~* '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'),
    phone         VARCHAR(30)  NOT NULL DEFAULT '',
    department_id INTEGER      NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    created_at    TIMESTAMP    NOT NULL DEFAULT NOW(),
    updated_at    TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS courses (
    id            SERIAL PRIMARY KEY,
    code          VARCHAR(12)  NOT NULL UNIQUE CHECK (code ~ '^[A-Z]{2,4}[0-9]{3}$'),
    title         VARCHAR(120) NOT NULL,
    course_type   VARCHAR(20)  NOT NULL REFERENCES course_types(code),
    credit_hours  SMALLINT     NOT NULL CHECK (credit_hours BETWEEN 1 AND 8),
    capacity      SMALLINT     NOT NULL CHECK (capacity BETWEEN 1 AND 500),
    department_id INTEGER      NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    teacher_id    INTEGER               REFERENCES teachers(id)    ON DELETE SET NULL,
    created_at    TIMESTAMP    NOT NULL DEFAULT NOW(),
    updated_at    TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS enrollments (
    id          SERIAL PRIMARY KEY,
    student_id  INTEGER     NOT NULL REFERENCES students(id) ON DELETE RESTRICT,
    course_id   INTEGER     NOT NULL REFERENCES courses(id)  ON DELETE RESTRICT,
    enrolled_on DATE        NOT NULL DEFAULT CURRENT_DATE,
    status      VARCHAR(10) NOT NULL DEFAULT 'Enrolled' CHECK (status IN ('Enrolled', 'Completed', 'Dropped')),
    CONSTRAINT uq_student_course UNIQUE (student_id, course_id)
);

CREATE TABLE IF NOT EXISTS assessments (
    id              SERIAL PRIMARY KEY,
    enrollment_id   INTEGER      NOT NULL REFERENCES enrollments(id)      ON DELETE CASCADE,
    assessment_type VARCHAR(20)  NOT NULL REFERENCES assessment_types(code),
    score           NUMERIC(5,2) NOT NULL CHECK (score BETWEEN 0 AND 100),
    assessed_on     DATE         NOT NULL DEFAULT CURRENT_DATE,
    CONSTRAINT uq_enrollment_assessment UNIQUE (enrollment_id, assessment_type)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id         BIGSERIAL PRIMARY KEY,
    table_name VARCHAR(40) NOT NULL,
    action     VARCHAR(10) NOT NULL,
    row_id     INTEGER,
    changed_by TEXT        NOT NULL DEFAULT current_user,
    changed_at TIMESTAMP   NOT NULL DEFAULT NOW(),
    details    JSONB
);
