"""Zero-config SQLite database initializer reusing the project's seed data."""

from pathlib import Path
import sqlite3

BASE_DIR = Path(__file__).resolve().parent
SEED_SQL_PATH = BASE_DIR / "seeds" / "seed_data.sql"

SQLITE_SCHEMA_AND_LOGIC = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS roles (
    role_id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_name TEXT NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE IF NOT EXISTS skills (
    skill_id INTEGER PRIMARY KEY AUTOINCREMENT,
    skill_name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'Technical' CHECK (category IN ('Technical', 'Core', 'Soft'))
);

CREATE TABLE IF NOT EXISTS students (
    student_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    branch TEXT NOT NULL,
    semester INTEGER NOT NULL,
    target_role_id INTEGER NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (target_role_id) REFERENCES roles(role_id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS learning_resources (
    resource_id INTEGER PRIMARY KEY AUTOINCREMENT,
    skill_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    resource_type TEXT NOT NULL DEFAULT 'Course' CHECK (resource_type IN ('Course', 'Video', 'Article', 'Project')),
    difficulty_level TEXT NOT NULL DEFAULT 'Beginner' CHECK (difficulty_level IN ('Beginner', 'Intermediate', 'Advanced')),
    url TEXT NOT NULL,
    FOREIGN KEY (skill_id) REFERENCES skills(skill_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_resource_skill_diff
    ON learning_resources(skill_id, difficulty_level);

CREATE TABLE IF NOT EXISTS quiz_questions (
    question_id INTEGER PRIMARY KEY AUTOINCREMENT,
    skill_id INTEGER NOT NULL,
    question_text TEXT NOT NULL,
    option_a TEXT NOT NULL,
    option_b TEXT NOT NULL,
    option_c TEXT NOT NULL,
    option_d TEXT NOT NULL,
    correct_option TEXT NOT NULL CHECK (correct_option IN ('A', 'B', 'C', 'D')),
    difficulty_level TEXT NOT NULL DEFAULT 'Beginner' CHECK (difficulty_level IN ('Beginner', 'Intermediate', 'Advanced')),
    FOREIGN KEY (skill_id) REFERENCES skills(skill_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS role_requirements (
    role_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    required_level INTEGER NOT NULL,
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK (priority IN ('High', 'Medium', 'Low')),
    PRIMARY KEY (role_id, skill_id),
    FOREIGN KEY (role_id) REFERENCES roles(role_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills(skill_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS student_skills (
    student_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    current_level INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'Self-Rated' CHECK (source IN ('Self-Rated', 'Quiz')),
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, skill_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills(skill_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    score_percent INTEGER NOT NULL,
    awarded_level INTEGER NOT NULL,
    attempted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills(skill_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS student_learning_plan (
    plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    resource_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'Not Started' CHECK (status IN ('Not Started', 'In Progress', 'Completed')),
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, resource_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    FOREIGN KEY (resource_id) REFERENCES learning_resources(resource_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS skill_audit_log (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    old_level INTEGER NOT NULL DEFAULT 0,
    new_level INTEGER NOT NULL,
    changed_via TEXT NOT NULL DEFAULT 'Self-Rated' CHECK (changed_via IN ('Self-Rated', 'Quiz')),
    changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(student_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills(skill_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_audit_student_time
    ON skill_audit_log(student_id, changed_at);

CREATE VIEW IF NOT EXISTS v_student_skill_gap AS
SELECT
    s.student_id,
    s.full_name,
    r.role_id,
    r.role_name,
    sk.skill_id,
    sk.skill_name,
    sk.category,
    rr.required_level,
    rr.priority,
    COALESCE(ss.current_level, 0) AS current_level,
    MAX(rr.required_level - COALESCE(ss.current_level, 0), 0) AS gap_score,
    CASE
        WHEN COALESCE(ss.current_level, 0) = 0 THEN 'Missing'
        WHEN COALESCE(ss.current_level, 0) < rr.required_level THEN 'Needs Improvement'
        ELSE 'Ready'
    END AS skill_status,
    CASE
        WHEN COALESCE(ss.current_level, 0) <= 1 THEN 'Beginner'
        WHEN COALESCE(ss.current_level, 0) <= 3 THEN 'Intermediate'
        ELSE 'Advanced'
    END AS recommended_difficulty
FROM students s
JOIN roles r ON s.target_role_id = r.role_id
JOIN role_requirements rr ON r.role_id = rr.role_id
JOIN skills sk ON rr.skill_id = sk.skill_id
LEFT JOIN student_skills ss
    ON s.student_id = ss.student_id AND sk.skill_id = ss.skill_id;

CREATE TRIGGER IF NOT EXISTS trg_update_skill_after_quiz
AFTER INSERT ON quiz_attempts
FOR EACH ROW
BEGIN
    INSERT INTO student_skills (student_id, skill_id, current_level, source)
    VALUES (NEW.student_id, NEW.skill_id, NEW.awarded_level, 'Quiz')
    ON CONFLICT(student_id, skill_id) DO UPDATE SET
        current_level = excluded.current_level,
        source = 'Quiz',
        updated_at = CURRENT_TIMESTAMP;
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_skill_insert
AFTER INSERT ON student_skills
FOR EACH ROW
BEGIN
    INSERT INTO skill_audit_log (student_id, skill_id, old_level, new_level, changed_via)
    VALUES (NEW.student_id, NEW.skill_id, 0, NEW.current_level, NEW.source);
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_skill_update
AFTER UPDATE ON student_skills
FOR EACH ROW
WHEN OLD.current_level <> NEW.current_level
BEGIN
    INSERT INTO skill_audit_log (student_id, skill_id, old_level, new_level, changed_via)
    VALUES (NEW.student_id, NEW.skill_id, OLD.current_level, NEW.current_level, NEW.source);
END;
"""


def convert_seed_sql_for_sqlite(seed_sql: str) -> str:
    """Adapt MySQL seed statements for SQLite execution."""
    lines = []
    for raw_line in seed_sql.splitlines():
        if raw_line.strip().upper().startswith("USE "):
            continue
        lines.append(raw_line)
    return "\n".join(lines).replace("INSERT IGNORE INTO", "INSERT OR IGNORE INTO")


def ensure_sqlite_initialized(db_path: Path):
    """Create and seed the SQLite database file if it is missing or uninitialized."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        table_count = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'students'"
        ).fetchone()[0]
        if table_count == 0:
            conn.executescript(SQLITE_SCHEMA_AND_LOGIC)
            seed_sql = convert_seed_sql_for_sqlite(SEED_SQL_PATH.read_text(encoding="utf-8"))
            conn.executescript(seed_sql)
            conn.commit()
    finally:
        conn.close()
