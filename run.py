"""Local entry point for running the CampusConnect Flask server.

Usage:
    python run.py
"""

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Never enable debug mode in production.
    env = os.getenv("FLASK_ENV", "development").strip().lower()
    debug_flag = env == "development" and os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host="127.0.0.1", port=5000, debug=debug_flag)
