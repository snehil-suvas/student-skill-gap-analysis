"""Database connection, dual-engine (MySQL / SQLite) selection, and query helpers."""

import sqlite3
from app.config import DB_CONFIG, DB_ENGINE, ENV_PATH, SQLITE_PATH
from database.sqlite_setup import ensure_sqlite_initialized

try:
    import pymysql
except ImportError:
    pymysql = None

INTEGRITY_ERRORS = (sqlite3.IntegrityError,) + ((pymysql.err.IntegrityError,) if pymysql else ())
OPERATIONAL_ERRORS = (sqlite3.OperationalError,) + ((pymysql.err.OperationalError,) if pymysql else ())

ENTITY_EXISTS_SQL = {
    "student": "SELECT 1 FROM students WHERE student_id = %s",
    "role": "SELECT 1 FROM roles WHERE role_id = %s",
    "skill": "SELECT 1 FROM skills WHERE skill_id = %s",
    "resource": "SELECT 1 FROM learning_resources WHERE resource_id = %s",
}

_active_engine = None
_sqlite_ready = False


def reset_engine_cache():
    """Clear cached database engine state (used by automated tests)."""
    global _active_engine, _sqlite_ready
    _active_engine = None
    _sqlite_ready = False


def _mysql_is_ready():
    """Return True when MySQL credentials work and target database is initialized."""
    if pymysql is None or not ENV_PATH.exists():
        return False
    if DB_CONFIG.get("password") == "your_mysql_password":
        return False
    try:
        conn = pymysql.connect(**DB_CONFIG, connect_timeout=2)
        try:
            with conn.cursor() as cur:
                cur.execute("SHOW TABLES LIKE 'students'")
                return cur.fetchone() is not None
        finally:
            conn.close()
    except Exception:
        return False


def resolve_engine():
    """Choose active database engine ('mysql' or 'sqlite')."""
    global _active_engine
    if _active_engine is not None:
        return _active_engine

    if DB_ENGINE == "sqlite":
        _active_engine = "sqlite"
    elif DB_ENGINE == "mysql":
        _active_engine = "mysql"
    else:
        _active_engine = "mysql" if _mysql_is_ready() else "sqlite"

    return _active_engine


def _dict_row_factory(cursor, row):
    """Map SQLite rows into dicts matching PyMySQL DictCursor output."""
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}


def get_connection():
    """Return a database connection for the active engine."""
    global _sqlite_ready
    engine = resolve_engine()

    if engine == "mysql":
        if pymysql is None:
            raise RuntimeError("PyMySQL is required when DB_ENGINE=mysql.")
        return pymysql.connect(
            **DB_CONFIG,
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )

    if not _sqlite_ready:
        ensure_sqlite_initialized(SQLITE_PATH)
        _sqlite_ready = True

    conn = sqlite3.connect(str(SQLITE_PATH))
    conn.row_factory = _dict_row_factory
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _run_execute(cur, sql, params=None, engine=None):
    """Execute SQL safely across MySQL (%s) and SQLite (?) parameter styles."""
    active = engine or resolve_engine()
    if active == "sqlite":
        sql = sql.replace("%s", "?")

    if params is None:
        cur.execute(sql)
    else:
        cur.execute(sql, params)


def query_all(sql, params=None):
    """Execute a SELECT query and return all rows as dicts."""
    engine = resolve_engine()
    conn = get_connection()
    try:
        cur = conn.cursor()
        try:
            _run_execute(cur, sql, params, engine=engine)
            return cur.fetchall()
        finally:
            cur.close()
    finally:
        conn.close()


def query_one(sql, params=None):
    """Execute a SELECT query and return the first row as a dict."""
    engine = resolve_engine()
    conn = get_connection()
    try:
        cur = conn.cursor()
        try:
            _run_execute(cur, sql, params, engine=engine)
            return cur.fetchone()
        finally:
            cur.close()
    finally:
        conn.close()


def execute_write(sql, params=None, return_lastrowid=False):
    """Execute an INSERT, UPDATE, or DELETE statement and commit."""
    engine = resolve_engine()
    conn = get_connection()
    try:
        cur = conn.cursor()
        try:
            _run_execute(cur, sql, params, engine=engine)
            last_id = cur.lastrowid
        finally:
            cur.close()
        conn.commit()
        return last_id if return_lastrowid else None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _sqlite_readiness_query(student_id, role_id=None):
    """Compute weighted role readiness in SQLite matching MySQL stored procedures."""
    where_clause = "WHERE r.role_id = ?" if role_id is not None else ""
    order_clause = "" if role_id is not None else "ORDER BY readiness_percent DESC, r.role_id ASC"
    params = (student_id, role_id) if role_id is not None else (student_id,)

    sql = f"""
        SELECT
            r.role_id,
            r.role_name,
            COUNT(rr.skill_id) AS total_required_skills,
            SUM(CASE WHEN COALESCE(ss.current_level, 0) >= rr.required_level THEN 1 ELSE 0 END) AS skills_met,
            ROUND(
                COALESCE(
                    SUM(
                        (CASE WHEN COALESCE(ss.current_level, 0) < rr.required_level
                              THEN COALESCE(ss.current_level, 0)
                              ELSE rr.required_level END) *
                        (CASE rr.priority WHEN 'High' THEN 3 WHEN 'Medium' THEN 2 ELSE 1 END) * 1.0
                    ) / NULLIF(
                        SUM(
                            rr.required_level *
                            (CASE rr.priority WHEN 'High' THEN 3 WHEN 'Medium' THEN 2 ELSE 1 END) * 1.0
                        ), 0
                    ) * 100.0,
                    0.0
                ),
                1
            ) AS readiness_percent
        FROM roles r
        JOIN role_requirements rr ON r.role_id = rr.role_id
        LEFT JOIN student_skills ss
            ON ss.skill_id = rr.skill_id AND ss.student_id = ?
        {where_clause}
        GROUP BY r.role_id, r.role_name
        {order_clause}
    """
    return sql, params


def call_procedure(proc_name, params=(), fetch_all=False):
    """Call a MySQL stored procedure or run its equivalent SQLite query."""
    if resolve_engine() == "sqlite":
        if proc_name == "sp_get_role_readiness":
            sql, q_params = _sqlite_readiness_query(params[0], params[1])
            return query_one(sql, q_params)
        if proc_name == "sp_get_all_role_readiness":
            sql, q_params = _sqlite_readiness_query(params[0], role_id=None)
            return query_all(sql, q_params)
        raise ValueError(f"Unsupported procedure for SQLite: {proc_name}")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.callproc(proc_name, params)
            result = cur.fetchall() if fetch_all else cur.fetchone()
            # Drain extra empty result sets emitted by stored procedures in PyMySQL.
            while cur.nextset():
                pass
            return result
    finally:
        conn.close()


def upsert_student_skill_record(student_id, skill_id, level):
    """Insert or update a student's self-rated proficiency level."""
    if resolve_engine() == "sqlite":
        execute_write(
            """
            INSERT INTO student_skills (student_id, skill_id, current_level, source)
            VALUES (%s, %s, %s, 'Self-Rated')
            ON CONFLICT(student_id, skill_id) DO UPDATE SET
                current_level = excluded.current_level,
                source = 'Self-Rated',
                updated_at = CURRENT_TIMESTAMP
            """,
            (student_id, skill_id, level),
        )
        return

    execute_write(
        """
        INSERT INTO student_skills (student_id, skill_id, current_level, source)
        VALUES (%s, %s, %s, 'Self-Rated')
        ON DUPLICATE KEY UPDATE
            current_level = VALUES(current_level),
            source = 'Self-Rated'
        """,
        (student_id, skill_id, level),
    )


def upsert_learning_plan_record(student_id, resource_id, status):
    """Insert or update a student's learning resource checklist status."""
    if resolve_engine() == "sqlite":
        execute_write(
            """
            INSERT INTO student_learning_plan (student_id, resource_id, status)
            VALUES (%s, %s, %s)
            ON CONFLICT(student_id, resource_id) DO UPDATE SET
                status = excluded.status,
                updated_at = CURRENT_TIMESTAMP
            """,
            (student_id, resource_id, status),
        )
        return

    execute_write(
        """
        INSERT INTO student_learning_plan (student_id, resource_id, status)
        VALUES (%s, %s, %s)
        ON DUPLICATE KEY UPDATE status = VALUES(status)
        """,
        (student_id, resource_id, status),
    )


def record_exists(entity, record_id):
    """Return True if a row with the given primary key exists."""
    return query_one(ENTITY_EXISTS_SQL[entity], (record_id,)) is not None
