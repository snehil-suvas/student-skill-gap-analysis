"""Comprehensive tests for SQL scripts, seed coverage, Flask routes, and edge cases."""

from decimal import Decimal
from pathlib import Path
import re
from unittest.mock import patch
import pymysql
import pytest
from app import create_app
import app.db as app_db
from app.db import _run_execute, reset_engine_cache
from app.routes.quiz import SECONDS_PER_QUESTION, score_to_level
from database.setup_db import SQL_FILES, database_initialized, parse_sql_statements

ROOT = Path(__file__).resolve().parent.parent


def test_all_sql_files_parse_cleanly():
    for sql_file in SQL_FILES:
        path = Path(sql_file)
        assert path.exists(), f"Missing SQL file: {path}"
        statements = parse_sql_statements(path.read_text(encoding="utf-8"))
        assert len(statements) >= 1, f"No statements parsed in {path}"


def test_parse_sql_supports_custom_db_name_and_rejects_unsafe_names():
    sample = "CREATE DATABASE IF NOT EXISTS skill_gap_db;\nUSE skill_gap_db;"
    stmts = parse_sql_statements(sample, target_db_name="college_db")
    assert stmts == [
        "CREATE DATABASE IF NOT EXISTS college_db",
        "USE college_db",
    ]

    with pytest.raises(ValueError):
        parse_sql_statements(sample, target_db_name="bad; DROP TABLE students;")


def test_database_initialized_checks_db_and_students_table():
    class FakeCursor:
        def __init__(self, responses):
            self.responses = list(responses)

        def execute(self, *_args):
            return None

        def fetchone(self):
            return self.responses.pop(0)

    assert database_initialized(FakeCursor([None]), "skill_gap_db") is False
    assert database_initialized(FakeCursor([("skill_gap_db",), (4,)]), "skill_gap_db") is False
    assert database_initialized(FakeCursor([("skill_gap_db",), (10,)]), "skill_gap_db") is True


def test_trigger_and_procedure_keep_internal_semicolons():
    trigger_sql = (ROOT / "database" / "logic" / "02_triggers.sql").read_text(encoding="utf-8")
    stmts = parse_sql_statements(trigger_sql)
    assert any("CREATE TRIGGER trg_update_skill_after_quiz" in s and "END" in s for s in stmts)
    assert any("CREATE TRIGGER trg_audit_skill_insert" in s and "END" in s for s in stmts)
    assert any("CREATE TRIGGER trg_audit_skill_update" in s and "END" in s for s in stmts)

    proc_sql = (ROOT / "database" / "logic" / "03_procedures.sql").read_text(encoding="utf-8")
    proc_stmts = parse_sql_statements(proc_sql)
    assert any("CREATE PROCEDURE sp_get_role_readiness" in s and "END" in s for s in proc_stmts)
    assert any("CREATE PROCEDURE sp_get_all_role_readiness" in s and "END" in s for s in proc_stmts)

    viva_sql = (ROOT / "docs" / "viva_queries.sql").read_text(encoding="utf-8")
    assert len(parse_sql_statements(viva_sql)) >= 6


def test_seed_data_covers_all_difficulties_and_quizzes_for_all_skills():
    seed_sql = (ROOT / "database" / "seeds" / "seed_data.sql").read_text(encoding="utf-8")
    resource_matches = re.findall(
        r"\(\d+,\s*(\d+),\s*'[^']+',\s*'[^']+',\s*'(Beginner|Intermediate|Advanced)'",
        seed_sql,
    )
    by_skill = {}
    for skill_id, difficulty in resource_matches:
        by_skill.setdefault(int(skill_id), set()).add(difficulty)

    for skill_id in range(1, 13):
        assert by_skill.get(skill_id) == {"Beginner", "Intermediate", "Advanced"}, (
            f"Skill {skill_id} missing difficulty resource coverage: {by_skill.get(skill_id)}"
        )

    quiz_matches = re.findall(
        r"\(\d+,\s*(\d+),\s*'[^']+',\s*'[^']+',\s*'[^']+',\s*'[^']+',\s*'[^']+',\s*'[ABCD]',\s*'(Beginner|Intermediate|Advanced)'",
        seed_sql,
    )
    quiz_counts = {}
    quiz_diffs = {}
    for skill_id, diff in quiz_matches:
        sid = int(skill_id)
        quiz_counts[sid] = quiz_counts.get(sid, 0) + 1
        quiz_diffs.setdefault(sid, set()).add(diff)
    for skill_id in range(1, 13):
        assert quiz_counts.get(skill_id, 0) >= 10
        assert quiz_diffs.get(skill_id) == {"Beginner", "Intermediate", "Advanced"}


def test_index_and_static_assets_serve():
    client = create_app().test_client()

    home_res = client.get("/")
    assert home_res.status_code == 200
    assert b"Student Skill Gap Analysis" in home_res.data
    assert client.get("/static/css/style.css").status_code == 200
    assert client.get("/static/js/main.js").status_code == 200


def test_operational_error_returns_503_json():
    client = create_app().test_client()
    with patch("app.routes.roles.query_all", side_effect=pymysql.err.OperationalError(2003, "Cannot connect")):
        res = client.get("/api/roles")

    assert res.status_code == 503
    assert "Database connection failed" in res.get_json()["error"]


def test_score_to_level_mapping():
    assert score_to_level(100) == 5
    assert score_to_level(75) == 4
    assert score_to_level(50) == 3
    assert score_to_level(25) == 2
    assert score_to_level(10) == 1
    assert score_to_level(0) == 0


def test_create_student_validation_and_role_check():
    client = create_app().test_client()

    assert client.post("/api/students", json={"full_name": "Test"}).status_code == 400
    assert client.post(
        "/api/students",
        json={"full_name": "Test", "email": "invalid-email", "branch": "CSE", "semester": 4},
    ).status_code == 400
    assert client.post(
        "/api/students",
        json={"full_name": "Test", "email": "t@college.edu", "branch": "CSE", "semester": 9},
    ).status_code == 400

    with patch("app.routes.students.record_exists", return_value=False):
        bad_role_res = client.post(
            "/api/students",
            json={"full_name": "Test", "email": "t@college.edu", "branch": "CSE", "semester": 4, "target_role_id": 99},
        )
        assert bad_role_res.status_code == 400
        assert "target role" in bad_role_res.get_json()["error"].lower()

    with patch("app.routes.students.record_exists", return_value=True), \
         patch("app.routes.students.execute_write", return_value=3):
        ok_res = client.post(
            "/api/students",
            json={"full_name": "Meera", "email": "meera@college.edu", "branch": "CSE", "semester": 5, "target_role_id": 1},
        )
        assert ok_res.status_code == 201
        assert ok_res.get_json()["student_id"] == 3


def test_update_target_role_validation():
    client = create_app().test_client()

    with patch("app.routes.students.record_exists", return_value=False):
        assert client.put("/api/students/999/role", json={"target_role_id": 1}).status_code == 404

    with patch("app.routes.students.record_exists", side_effect=[True, False]):
        assert client.put("/api/students/1/role", json={"target_role_id": 999}).status_code == 400

    with patch("app.routes.students.record_exists", return_value=True), \
         patch("app.routes.students.execute_write") as mock_write:
        res = client.put("/api/students/1/role", json={"target_role_id": None})
        assert res.status_code == 200
        mock_write.assert_called_once()


def test_upsert_skill_and_plan_validation():
    client = create_app().test_client()

    with patch("app.routes.students.record_exists", side_effect=[True, False]):
        assert client.post("/api/students/1/skills", json={"skill_id": 999, "current_level": 3}).status_code == 400

    with patch("app.routes.students.record_exists", return_value=True), \
         patch("app.routes.students.upsert_student_skill_record") as mock_upsert:
        res = client.post("/api/students/1/skills", json={"skill_id": 1, "current_level": 9})
        assert res.status_code == 200
        # Level should be clamped to max 5 before SQL write.
        assert mock_upsert.call_args[0][2] == 5

    with patch("app.routes.students.record_exists", return_value=True):
        assert client.post("/api/students/1/plan", json={"resource_id": 1, "status": "Bogus"}).status_code == 400


def test_run_execute_omits_params_when_none():
    calls = []

    class FakeCursor:
        def execute(self, *args):
            calls.append(args)

    _run_execute(FakeCursor(), "SELECT * FROM t WHERE x LIKE '%a%'", None)
    assert calls == [("SELECT * FROM t WHERE x LIKE '%a%'",)]


def test_get_quiz_includes_time_limit():
    client = create_app().test_client()
    fake_questions = [{"question_id": i, "question_text": f"Q{i}"} for i in range(1, 13)]

    with patch("app.routes.quiz.query_all", return_value=fake_questions):
        res = client.get("/api/quiz/1")

    assert res.status_code == 200
    body = res.get_json()
    assert len(body["questions"]) == 12
    assert body["time_limit_seconds"] == 12 * SECONDS_PER_QUESTION


def test_submit_quiz_validation_and_grading():
    client = create_app().test_client()
    fake_questions = [
        {"question_id": 1, "correct_option": "B"},
        {"question_id": 2, "correct_option": "C"},
    ]

    assert client.post("/api/quiz/1/submit", json={"student_id": "abc", "answers": {}}).status_code == 400
    assert client.post("/api/quiz/1/submit", json={"student_id": 1, "answers": ["B"]}).status_code == 400

    with patch("app.routes.quiz.record_exists", return_value=False):
        assert client.post("/api/quiz/1/submit", json={"student_id": 999, "answers": {"1": "B"}}).status_code == 404

    with patch("app.routes.quiz.record_exists", return_value=True), \
         patch("app.routes.quiz.query_all", return_value=fake_questions), \
         patch("app.routes.quiz.execute_write") as mock_write:
        res = client.post(
            "/api/quiz/1/submit",
            json={"student_id": 1, "answers": {"1": "B", "2": "C"}},
        )

    assert res.status_code == 200
    body = res.get_json()
    assert body["correct"] == 2
    assert body["score_percent"] == 100
    assert body["awarded_level"] == 5
    assert len(body["review"]) == 2
    assert body["review"][0]["is_correct"] is True
    assert body["review"][0]["correct_option"] == "B"
    mock_write.assert_called_once()


def test_student_gap_returns_readiness_comparison_audit_and_recommendations():
    client = create_app().test_client()
    fake_student = {"student_id": 1, "full_name": "Riya", "branch": "CSE", "semester": 6, "target_role_id": 1}
    fake_comparison = [
        {"role_id": 1, "role_name": "Data Analyst", "total_required_skills": 2, "skills_met": Decimal(1), "readiness_percent": Decimal("65.0")},
        {"role_id": 2, "role_name": "Backend Developer", "total_required_skills": 3, "skills_met": Decimal(1), "readiness_percent": Decimal("40.0")},
    ]
    fake_readiness = {"role_id": 1, "role_name": "Data Analyst", "total_required_skills": 2, "skills_met": Decimal(1), "readiness_percent": Decimal("65.0")}
    fake_audit = [{"log_id": 1, "skill_name": "SQL", "old_level": 0, "new_level": 2, "changed_via": "Self-Rated", "changed_at": "2026-12-02 19:30"}]
    fake_gaps = [{"skill_id": 2, "skill_name": "Python", "required_level": 4, "current_level": Decimal(2), "gap_score": 2}]
    fake_recs = [{"resource_id": 4, "skill_id": 2, "skill_name": "Python", "title": "Python Basics", "status": "Not Started"}]

    with patch("app.routes.students.query_one", return_value=fake_student), \
         patch("app.routes.students.call_procedure", side_effect=[fake_comparison, fake_readiness]), \
         patch("app.routes.students.query_all", side_effect=[fake_audit, fake_gaps, fake_recs]):
        res = client.get("/api/students/1/gap")

    assert res.status_code == 200
    body = res.get_json()
    assert body["readiness"]["readiness_percent"] == 65.0
    assert body["gaps"][0]["current_level"] == 2
    assert isinstance(body["gaps"][0]["current_level"], int)
    assert len(body["role_comparison"]) == 2
    assert len(body["audit_log"]) == 1
    assert len(body["recommendations"]) == 1


def test_student_gap_handles_null_target_role():
    client = create_app().test_client()
    fake_student = {"student_id": 1, "full_name": "Riya", "branch": "CSE", "semester": 6, "target_role_id": None}

    with patch("app.routes.students.query_one", return_value=fake_student), \
         patch("app.routes.students.call_procedure", return_value=[]), \
         patch("app.routes.students.query_all", return_value=[]):
        res = client.get("/api/students/1/gap")

    assert res.status_code == 200
    body = res.get_json()
    assert body["readiness"] is None
    assert body["gaps"] == []


def test_analytics_normalizes_decimal_values_and_supports_branch_filter():
    client = create_app().test_client()
    fake_branches = [{"branch": "CSE"}, {"branch": "IT"}]
    fake_rows = [
        {"skill_name": "Python", "students_evaluated": Decimal(2), "students_with_gap": Decimal(1), "avg_gap": Decimal("2.00")}
    ]

    with patch("app.routes.roles.query_all", side_effect=[fake_branches, fake_rows]) as mock_query:
        res = client.get("/api/analytics?branch=CSE")

    assert res.status_code == 200
    body = res.get_json()
    assert body["branches"] == ["CSE", "IT"]
    row = body["rows"][0]
    assert row["students_evaluated"] == 2
    assert row["avg_gap"] == 2.0
    assert mock_query.call_args_list[1][0][1] == ("CSE", "CSE")


def test_delete_student_calls_mysql_delete():
    client = create_app().test_client()

    with patch("app.routes.students.record_exists", return_value=True), \
         patch("app.routes.students.execute_write") as mock_write:
        res = client.delete("/api/students/1")

    assert res.status_code == 200
    mock_write.assert_called_once()


def test_delete_missing_student_returns_404():
    client = create_app().test_client()

    with patch("app.routes.students.record_exists", return_value=False):
        res = client.delete("/api/students/999")

    assert res.status_code == 404


def test_sqlite_end_to_end_zero_config_flow(tmp_path, monkeypatch):
    sqlite_file = tmp_path / "portable_test.db"
    monkeypatch.setattr(app_db, "DB_ENGINE", "sqlite")
    monkeypatch.setattr(app_db, "SQLITE_PATH", sqlite_file)
    reset_engine_cache()

    try:
        client = create_app().test_client()

        health = client.get("/api/health").get_json()
        assert health == {"status": "ok", "engine": "sqlite"}

        roles = client.get("/api/roles").get_json()
        assert len(roles) == 8

        gap_riya = client.get("/api/students/1/gap").get_json()
        assert gap_riya["readiness"]["readiness_percent"] == 50.0
        assert gap_riya["readiness"]["skills_met"] == 2
        assert len(gap_riya["role_comparison"]) == 8

        created = client.post(
            "/api/students",
            json={"full_name": "Demo Student", "email": "demo@test.edu", "branch": "CSE", "semester": 4, "target_role_id": 1},
        )
        assert created.status_code == 201
        new_id = created.get_json()["student_id"]

        assert client.post(f"/api/students/{new_id}/skills", json={"skill_id": 1, "current_level": 3}).status_code == 200
        assert client.post(f"/api/students/{new_id}/plan", json={"resource_id": 4, "status": "In Progress"}).status_code == 200

        quiz_res = client.post(
            "/api/quiz/1/submit",
            json={"student_id": new_id, "answers": {"1": "B", "2": "C"}},
        )
        assert quiz_res.status_code == 200
        assert len(quiz_res.get_json()["review"]) == 12

        updated_gap = client.get(f"/api/students/{new_id}/gap").get_json()
        assert len(updated_gap["audit_log"]) >= 2

        analytics = client.get("/api/analytics?branch=CSE").get_json()
        assert "CSE" in analytics["branches"]

        assert client.delete(f"/api/students/{new_id}").status_code == 200
    finally:
        reset_engine_cache()
