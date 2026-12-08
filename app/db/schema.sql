CREATE TABLE IF NOT EXISTS job (
    job_id        VARCHAR(16) PRIMARY KEY,
    job_name      VARCHAR(64) NOT NULL,
    direction     VARCHAR(32),
    city          VARCHAR(32),
    org_type      VARCHAR(32),
    org_name      VARCHAR(64),
    description   TEXT,
    education     VARCHAR(16),
    major         VARCHAR(32),
    political     VARCHAR(32),
    experience    INTEGER,
    updated_at    DATE,
    data_attr     VARCHAR(32),
    remark        VARCHAR(255),
    status        VARCHAR(16) NOT NULL DEFAULT 'valid'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS tag_dict (
    tag_id         VARCHAR(16) PRIMARY KEY,
    tag_name       VARCHAR(32) NOT NULL,
    category       VARCHAR(32),
    value_type     VARCHAR(16),
    value_form     VARCHAR(8),
    allowed_values TEXT,
    match_rule     VARCHAR(32),
    source         VARCHAR(64),
    note           TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS job_tag (
    job_id     VARCHAR(16) NOT NULL,
    tag_id     VARCHAR(16) NOT NULL,
    tag_value  VARCHAR(32),
    evidence   TEXT,
    PRIMARY KEY (job_id, tag_id),
    FOREIGN KEY (job_id) REFERENCES job(job_id),
    FOREIGN KEY (tag_id) REFERENCES tag_dict(tag_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS knowledge_base (
    kb_id       VARCHAR(16) PRIMARY KEY,
    job_id      VARCHAR(16),
    kb_type     VARCHAR(16),
    title       VARCHAR(128),
    content     TEXT,
    restriction TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS user_preference (
    session_id     VARCHAR(32) NOT NULL,
    tag_id         VARCHAR(16) NOT NULL,
    tag_value      VARCHAR(64),
    condition_type VARCHAR(16),
    source_text    TEXT,
    updated_at     TIMESTAMP,
    PRIMARY KEY (session_id, tag_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE INDEX idx_job_city_dir ON job(city, direction);
CREATE INDEX idx_jobtag_tag  ON job_tag(tag_id, tag_value);
