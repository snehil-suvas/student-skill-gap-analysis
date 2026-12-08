"""Routes for student profiles, skill gaps, and personalised learning plans."""

from flask import Blueprint, jsonify, request
from app.db import (
    INTEGRITY_ERRORS,
    call_procedure,
    execute_write,
    query_all,
    query_one,
    record_exists,
    upsert_learning_plan_record,
    upsert_student_skill_record,
)

students_bp = Blueprint("students", __name__, url_prefix="/api/students")
VALID_PLAN_STATUSES = ("Not Started", "In Progress", "Completed")


def parse_positive_int(value):
    """Parse an integer > 0, returning None when invalid."""
    try:
        parsed = int(value)
        return parsed if parsed > 0 else None
    except (TypeError, ValueError):
        return None


def is_valid_email(email):
    """Perform basic email format validation."""
    if not email or " " in email or email.count("@") != 1:
        return False
    local, domain = email.split("@")
    return bool(local) and "." in domain and not domain.startswith(".") and not domain.endswith(".")


@students_bp.route("", methods=["GET"])
def list_students():
    """Return all registered students with their target role name."""
    rows = query_all("""
        SELECT s.student_id, s.full_name, s.email, s.branch, s.semester,
               s.target_role_id, r.role_name
        FROM students s
        LEFT JOIN roles r ON s.target_role_id = r.role_id
        ORDER BY s.student_id
    """)
    return jsonify(rows)


@students_bp.route("", methods=["POST"])
def create_student():
    """Create a new student profile."""
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip()
    branch = (data.get("branch") or "").strip()
    raw_role_id = data.get("target_role_id")

    try:
        semester = int(data.get("semester", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Semester must be a number between 1 and 8."}), 400

    if not full_name or not branch or not (1 <= semester <= 8):
        return jsonify({"error": "Name, email, branch, and semester (1-8) are required."}), 400
    if not is_valid_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400

    target_role_id = None
    if raw_role_id not in (None, ""):
        target_role_id = parse_positive_int(raw_role_id)
        if not target_role_id or not record_exists("role", target_role_id):
            return jsonify({"error": "Selected target role does not exist."}), 400

    try:
        student_id = execute_write(
            """
            INSERT INTO students (full_name, email, branch, semester, target_role_id)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (full_name, email, branch, semester, target_role_id),
            return_lastrowid=True,
        )
        return jsonify({"student_id": student_id, "message": "Student created."}), 201
    except INTEGRITY_ERRORS:
        return jsonify({"error": "A student with this email already exists."}), 400


@students_bp.route("/<int:student_id>", methods=["DELETE"])
def delete_student(student_id):
    """Delete a student profile and cascade their skill/quiz/plan rows."""
    if not record_exists("student", student_id):
        return jsonify({"error": "Student not found."}), 404

    execute_write("DELETE FROM students WHERE student_id = %s", (student_id,))
    return jsonify({"message": "Student deleted."})


@students_bp.route("/<int:student_id>/role", methods=["PUT"])
def update_target_role(student_id):
    """Update the target career role for a student."""
    if not record_exists("student", student_id):
        return jsonify({"error": "Student not found."}), 404

    data = request.get_json(silent=True) or {}
    raw_role_id = data.get("target_role_id")
    role_id = None
    if raw_role_id not in (None, ""):
        role_id = parse_positive_int(raw_role_id)
        if not role_id or not record_exists("role", role_id):
            return jsonify({"error": "Selected target role does not exist."}), 400

    execute_write(
        "UPDATE students SET target_role_id = %s WHERE student_id = %s",
        (role_id, student_id),
    )
    return jsonify({"message": "Target role updated."})


def normalize_readiness(row):
    """Convert MySQL Decimal aggregates in readiness rows to JSON-safe numbers."""
    if not row:
        return None
    row["skills_met"] = int(row["skills_met"] or 0)
    row["readiness_percent"] = float(row["readiness_percent"] or 0)
    return row


@students_bp.route("/<int:student_id>/gap", methods=["GET"])
def get_student_gap(student_id):
    """Return readiness, role comparison, skill gaps, resources, and audit history."""
    student = query_one(
        "SELECT student_id, full_name, branch, semester, target_role_id FROM students WHERE student_id = %s",
        (student_id,),
    )
    if not student:
        return jsonify({"error": "Student not found."}), 404

    comparison_rows = call_procedure("sp_get_all_role_readiness", (student_id,), fetch_all=True) or []
    role_comparison = [normalize_readiness(r) for r in comparison_rows]

    audit_log = query_all(
        """
        SELECT a.log_id, sk.skill_name, a.old_level, a.new_level, a.changed_via, a.changed_at
        FROM skill_audit_log a
        JOIN skills sk ON a.skill_id = sk.skill_id
        WHERE a.student_id = %s
        ORDER BY a.changed_at DESC, a.log_id DESC
        LIMIT 10
        """,
        (student_id,),
    )
    for entry in audit_log:
        if entry.get("changed_at") is not None:
            entry["changed_at"] = str(entry["changed_at"])[:16]

    if not student["target_role_id"]:
        return jsonify({
            "student": student,
            "readiness": None,
            "role_comparison": role_comparison,
            "gaps": [],
            "recommendations": [],
            "audit_log": audit_log,
        })

    readiness = normalize_readiness(
        call_procedure("sp_get_role_readiness", (student_id, student["target_role_id"]))
    )

    gaps = query_all(
        """
        SELECT skill_id, skill_name, category, required_level, priority,
               current_level, gap_score, skill_status, recommended_difficulty
        FROM v_student_skill_gap
        WHERE student_id = %s
        ORDER BY gap_score DESC,
                 CASE priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END
        """,
        (student_id,),
    )
    for gap in gaps:
        gap["skill_id"] = int(gap["skill_id"])
        gap["required_level"] = int(gap["required_level"])
        gap["current_level"] = int(gap["current_level"] or 0)
        gap["gap_score"] = int(gap["gap_score"] or 0)

    recommendations = query_all(
        """
        SELECT lr.resource_id, g.skill_id, g.skill_name, lr.title,
               lr.resource_type, lr.difficulty_level, lr.url,
               IFNULL(slp.status, 'Not Started') AS status
        FROM v_student_skill_gap g
        JOIN learning_resources lr
            ON lr.skill_id = g.skill_id
           AND lr.difficulty_level = g.recommended_difficulty
        LEFT JOIN student_learning_plan slp
            ON slp.student_id = g.student_id AND slp.resource_id = lr.resource_id
        WHERE g.student_id = %s AND g.gap_score > 0
        ORDER BY g.gap_score DESC,
                 CASE g.priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END
        """,
        (student_id,),
    )

    return jsonify({
        "student": student,
        "readiness": readiness,
        "role_comparison": role_comparison,
        "gaps": gaps,
        "recommendations": recommendations,
        "audit_log": audit_log,
    })


@students_bp.route("/<int:student_id>/skills", methods=["POST"])
def upsert_student_skill(student_id):
    """Save or update a student's self-rated proficiency level (0-5)."""
    if not record_exists("student", student_id):
        return jsonify({"error": "Student not found."}), 404

    data = request.get_json(silent=True) or {}
    skill_id = parse_positive_int(data.get("skill_id"))
    if not skill_id or not record_exists("skill", skill_id):
        return jsonify({"error": "Valid skill_id is required."}), 400

    try:
        level = max(0, min(5, int(data.get("current_level", 0))))
    except (TypeError, ValueError):
        return jsonify({"error": "current_level must be an integer from 0 to 5."}), 400

    upsert_student_skill_record(student_id, skill_id, level)
    return jsonify({"message": "Skill level saved."})


@students_bp.route("/<int:student_id>/plan", methods=["POST"])
def update_learning_plan(student_id):
    """Update a student's completion status for a recommended resource."""
    if not record_exists("student", student_id):
        return jsonify({"error": "Student not found."}), 404

    data = request.get_json(silent=True) or {}
    resource_id = parse_positive_int(data.get("resource_id"))
    status = data.get("status", "Not Started")

    if not resource_id or not record_exists("resource", resource_id):
        return jsonify({"error": "Valid resource_id is required."}), 400
    if status not in VALID_PLAN_STATUSES:
        return jsonify({"error": "Invalid status."}), 400

    upsert_learning_plan_record(student_id, resource_id, status)
    return jsonify({"message": "Learning plan updated."})
