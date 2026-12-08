"""Routes serving rendered HTML pages."""

from flask import Blueprint, render_template

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Serve the main skill-gap dashboard page."""
    return render_template("index.html")
