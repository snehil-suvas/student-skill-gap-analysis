"""Routes for roles, skills, and batch-wide gap analytics."""

from flask import Blueprint, jsonify, request
from app.db import query_all, resolve_engine

roles_bp = Blueprint("roles", __name__, url_prefix="/api")


@roles_bp.route("/health", methods=["GET"])
def health_check():
    """Report active backend health and selected database engine."""
    return jsonify({"status": "ok", "engine": resolve_engine()})


@roles_bp.route("/roles", methods=["GET"])
def list_roles():
    """Return all available target career roles."""
    rows = query_all("SELECT role_id, role_name, description FROM roles ORDER BY role_id")
    return jsonify(rows)


@roles_bp.route("/skills", methods=["GET"])
def list_skills():
    """Return the master catalog of skills."""
    rows = query_all("SELECT skill_id, skill_name, category FROM skills ORDER BY skill_name")
    return jsonify(rows)


@roles_bp.route("/analytics", methods=["GET"])
def get_analytics():
    """Aggregate skill gaps across all students or a single branch."""
    branch = (request.args.get("branch") or "").strip()
    if branch.lower() == "all":
        branch = ""

    branch_rows = query_all("SELECT DISTINCT branch FROM students ORDER BY branch")
    branches = [row["branch"] for row in branch_rows]

    rows = query_all(
        """
        SELECT g.skill_name,
               COUNT(*) AS students_evaluated,
               SUM(CASE WHEN g.gap_score > 0 THEN 1 ELSE 0 END) AS students_with_gap,
               ROUND(AVG(g.gap_score), 2) AS avg_gap
        FROM v_student_skill_gap g
        JOIN students s ON g.student_id = s.student_id
        WHERE (%s = '' OR s.branch = %s)
        GROUP BY g.skill_id, g.skill_name
        ORDER BY avg_gap DESC, students_with_gap DESC
        """,
        (branch, branch),
    )
    for row in rows:
        row["students_evaluated"] = int(row["students_evaluated"] or 0)
        row["students_with_gap"] = int(row["students_with_gap"] or 0)
        row["avg_gap"] = float(row["avg_gap"] or 0)

    return jsonify({"branches": branches, "rows": rows})
