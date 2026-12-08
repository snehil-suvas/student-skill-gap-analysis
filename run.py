"""Application entry point with offline vendor fallback and automatic browser launch."""

from pathlib import Path
import os
import socket
import sys
import threading
import webbrowser

ROOT_DIR = Path(__file__).resolve().parent
VENDOR_DIR = ROOT_DIR / "vendor"


def _ensure_dependencies():
    """Add bundled vendor/ packages to sys.path when Flask is not installed globally."""
    try:
        import flask  # noqa: F401
    except ImportError:
        if VENDOR_DIR.exists() and str(VENDOR_DIR) not in sys.path:
            sys.path.insert(0, str(VENDOR_DIR))


def _find_available_port(preferred_port: int) -> int:
    """Return preferred_port if free, otherwise find the next free local port."""
    for candidate in range(preferred_port, preferred_port + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", candidate)) != 0:
                return candidate
    return preferred_port


_ensure_dependencies()

from app import create_app  # noqa: E402
from app.config import FLASK_DEBUG, FLASK_PORT  # noqa: E402
from app.db import resolve_engine  # noqa: E402

app = create_app()


if __name__ == "__main__":
    engine = resolve_engine()
    port = int(os.environ.get("ACTIVE_PORT") or _find_available_port(FLASK_PORT))
    os.environ["ACTIVE_PORT"] = str(port)
    url = f"http://127.0.0.1:{port}"

    should_open = os.environ.get("OPEN_BROWSER", "").lower() == "true"
    is_serving_process = (not FLASK_DEBUG) or (os.environ.get("WERKZEUG_RUN_MAIN") == "true")

    if is_serving_process:
        print(f"Starting Skill Gap Analyzer ({engine.upper()} mode) at {url}")
        if should_open:
            threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    app.run(debug=FLASK_DEBUG, port=port)
