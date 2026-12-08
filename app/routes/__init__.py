"""Blueprint registration for the web and API routes."""

from app.routes.main import main_bp
from app.routes.roles import roles_bp
from app.routes.students import students_bp
from app.routes.quiz import quiz_bp


def register_blueprints(app):
    """Attach all route blueprints to the Flask app."""
    app.register_blueprint(main_bp)
    app.register_blueprint(roles_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(quiz_bp)
