"""Routes for skill assessment quizzes and automatic proficiency updates."""

from flask import Blueprint, jsonify, request
from app.db import execute_write, query_all, record_exists

quiz_bp = Blueprint("quiz", __name__, url_prefix="/api/quiz")
SECONDS_PER_QUESTION = 45


def score_to_level(score_percent):
    """Map a percentage score (0-100) to the 0-5 proficiency scale."""
    thresholds = [(90, 5), (75, 4), (50, 3), (25, 2), (1, 1)]
    for cutoff, level in thresholds:
        if score_percent >= cutoff:
            return level
    return 0


@quiz_bp.route("/<int:skill_id>", methods=["GET"])
def get_quiz(skill_id):
    """Return quiz questions for a skill without exposing correct answers."""
    questions = query_all(
        """
        SELECT question_id, question_text, option_a, option_b, option_c, option_d, difficulty_level
        FROM quiz_questions
        WHERE skill_id = %s
        ORDER BY question_id
        """,
        (skill_id,),
    )
    return jsonify({
        "skill_id": skill_id,
        "questions": questions,
        "time_limit_seconds": len(questions) * SECONDS_PER_QUESTION,
    })


@quiz_bp.route("/<int:skill_id>/submit", methods=["POST"])
def submit_quiz(skill_id):
    """Grade quiz answers and record the attempt (trigger updates student_skills)."""
    data = request.get_json(silent=True) or {}
    answers = data.get("answers")
    if answers is None:
        answers = {}

    try:
        student_id = int(data.get("student_id", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Valid student_id is required."}), 400

    if student_id <= 0:
        return jsonify({"error": "Valid student_id is required."}), 400
    if not isinstance(answers, dict):
        return jsonify({"error": "answers must be an object mapping question_id to option."}), 400
    if not record_exists("student", student_id):
        return jsonify({"error": "Student not found."}), 404

    questions = query_all(
        "SELECT question_id, correct_option FROM quiz_questions WHERE skill_id = %s",
        (skill_id,),
    )
    if not questions:
        return jsonify({"error": "No questions found for this skill."}), 404

    correct = 0
    review = []
    for q in questions:
        qid = str(q["question_id"])
        selected = answers.get(qid)
        is_correct = selected == q["correct_option"]
        if is_correct:
            correct += 1
        review.append({
            "question_id": q["question_id"],
            "selected_option": selected,
            "correct_option": q["correct_option"],
            "is_correct": is_correct,
        })

    total = len(questions)
    score_percent = round((correct / total) * 100)
    awarded_level = score_to_level(score_percent)

    execute_write(
        """
        INSERT INTO quiz_attempts (student_id, skill_id, score_percent, awarded_level)
        VALUES (%s, %s, %s, %s)
        """,
        (student_id, skill_id, score_percent, awarded_level),
    )

    return jsonify({
        "correct": correct,
        "total": total,
        "score_percent": score_percent,
        "awarded_level": awarded_level,
        "review": review,
    })
