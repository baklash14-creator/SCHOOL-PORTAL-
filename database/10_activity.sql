CREATE TABLE IF NOT EXISTS login_history (
    id        BIGSERIAL PRIMARY KEY,
    logged_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    username  TEXT,
    role      VARCHAR(20),
    success   BOOLEAN      NOT NULL,
    detail    TEXT         NOT NULL DEFAULT '',
    machine   TEXT         NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_login_history_time ON login_history (logged_at DESC);

CREATE TABLE IF NOT EXISTS activity_log (
    id         BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    username   TEXT,
    role       VARCHAR(20),
    action     VARCHAR(40) NOT NULL,
    detail     TEXT        NOT NULL DEFAULT ''
);
ALTER TABLE activity_log ALTER COLUMN created_at TYPE TIMESTAMPTZ;
CREATE INDEX IF NOT EXISTS idx_activity_created ON activity_log (created_at DESC);