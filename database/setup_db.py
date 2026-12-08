"""Initialize the MySQL schema, views, triggers, procedures, and seed data."""

from pathlib import Path
import os
import re
import sys
import pymysql
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
DEFAULT_DB_NAME = "skill_gap_db"

SQL_FILES = [
    BASE_DIR / "schema" / "01_core_tables.sql",
    BASE_DIR / "schema" / "02_resource_quiz_tables.sql",
    BASE_DIR / "schema" / "03_relationship_tables.sql",
    BASE_DIR / "schema" / "04_audit_and_indexes.sql",
    BASE_DIR / "logic" / "01_views.sql",
    BASE_DIR / "logic" / "02_triggers.sql",
    BASE_DIR / "logic" / "03_procedures.sql",
    BASE_DIR / "seeds" / "seed_data.sql",
]


def parse_sql_statements(sql_text, target_db_name=None):
    """Split a MySQL script into executable statements, respecting DELIMITER blocks."""
    if target_db_name:
        if not re.fullmatch(r"[A-Za-z0-9_]+", target_db_name):
            raise ValueError("DB_NAME may contain only letters, digits, and underscores.")
        sql_text = sql_text.replace(DEFAULT_DB_NAME, target_db_name)

    statements = []
    delimiter = ";"
    buffer = []

    for raw_line in sql_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("--"):
            continue

        if stripped.upper().startswith("DELIMITER "):
            delimiter = stripped.split(None, 1)[1].strip()
            continue

        buffer.append(raw_line)
        joined = "\n".join(buffer).rstrip()
        if joined.endswith(delimiter):
            statement = joined[: -len(delimiter)].strip()
            if statement:
                statements.append(statement)
            buffer = []

    leftover = "\n".join(buffer).strip()
    if leftover:
        statements.append(leftover)

    return statements


def database_initialized(cur, db_name):
    """Return True when target database already exists and has all 10 core tables."""
    cur.execute("SHOW DATABASES LIKE %s", (db_name,))
    if not cur.fetchone():
        return False
    cur.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_schema = %s AND table_type = 'BASE TABLE'
        """,
        (db_name,),
    )
    row = cur.fetchone()
    return bool(row and row[0] >= 10)


def run_setup(if_needed=False):
    """Execute all database SQL files in dependency order."""
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        print("Missing .env file. Copy .env.example to .env and add your MySQL password first.")
        sys.exit(1)

    load_dotenv(env_path)
    target_db_name = os.getenv("DB_NAME", DEFAULT_DB_NAME)
    db_password = os.getenv("DB_PASSWORD", "")

    if db_password == "your_mysql_password":
        print("Please replace 'your_mysql_password' in .env with your actual MySQL password.")
        sys.exit(1)

    try:
        conn = pymysql.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", 3306)),
            user=os.getenv("DB_USER", "root"),
            password=db_password,
            charset="utf8",
            autocommit=True,
        )
    except pymysql.err.OperationalError as err:
        print(f"Could not connect to MySQL: {err}")
        print("Check DB_HOST, DB_PORT, DB_USER, and DB_PASSWORD in your .env file.")
        sys.exit(1)

    try:
        with conn.cursor() as cur:
            if if_needed and database_initialized(cur, target_db_name):
                print(f"Database '{target_db_name}' is already initialized.")
                return

            for sql_file in SQL_FILES:
                print(f"Running {sql_file.relative_to(PROJECT_ROOT)}...")
                statements = parse_sql_statements(
                    sql_file.read_text(encoding="utf-8"),
                    target_db_name=target_db_name,
                )
                for stmt in statements:
                    cur.execute(stmt)
        print("Database setup complete.")
    finally:
        conn.close()


if __name__ == "__main__":
    run_setup(if_needed="--if-needed" in sys.argv[1:])
