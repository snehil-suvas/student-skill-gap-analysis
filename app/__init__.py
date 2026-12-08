"""Flask application factory and error handling."""

from flask import Flask, jsonify
from app.config import ROOT_DIR
from app.db import INTEGRITY_ERRORS, OPERATIONAL_ERRORS
from app.routes import register_blueprints


def create_app():
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder=str(ROOT_DIR / "templates"),
        static_folder=str(ROOT_DIR / "static"),
    )

    register_blueprints(app)

    @app.errorhandler(Exception)
    def handle_database_errors(err):
        if isinstance(err, OPERATIONAL_ERRORS):
            return jsonify({
                "error": "Database connection failed. Check your database settings.",
                "details": str(err),
            }), 503
        if isinstance(err, INTEGRITY_ERRORS):
            return jsonify({
                "error": "Database constraint error.",
                "details": str(err),
            }), 400
        raise err

    return app
