# CampusConnect — Smart Student Ecosystem

CampusConnect is a beginner-friendly, modular Flask web application designed to help college students manage internships, hackathon teams, academic resources, college events, and career guidance in one place.

> **Current Status:** Phase 0 (Project foundation and database configuration) complete. Features from Phases 1–7 are planned and not yet built.

## Implemented (Phase 0)

- Flask application factory (`create_app`) in `app/__init__.py`
- Environment-based configuration classes (`DevelopmentConfig`, `TestingConfig`, `ProductionConfig`) in `app/config.py`
- Shared Flask extensions (`db`, `login_manager`, `csrf`) in `app/extensions.py`
- Ten relational SQLAlchemy models with foreign keys, check constraints, unique constraints, and UTC timestamps in `app/models/`
- SQLite foreign key enforcement (`PRAGMA foreign_keys=ON`)
- Minimal Phase 0 landing status page (`/`) and JSON database health check (`/health`)
- Database initialization script (`scripts/init_db.py`) and idempotent fictional demo seed script (`scripts/seed_db.py`)
- Automated Phase 0 Pytest suite (`tests/test_phase0_foundation.py`)
- GitHub Actions CI workflow (`.github/workflows/ci.yml`)

## Planned (Phases 1–7)

- **Phase 1:** Authentication (register/login/logout), polished homepage, student profile, and personalized dashboard with Chart.js
- **Phase 2:** Internship portal, search/filtering, save/unsave, and application tracker
- **Phase 3:** Hackathon team finder, join requests, and owner accept/reject workflows
- **Phase 4:** Study resources (validated upload/download, safe filenames) and college events
- **Phase 5:** Optional Gemini AI career assistant with non-AI fallback
- **Phase 6:** Rate limiting, admin panel, reported content moderation, security hardening, and UI polish
- **Phase 7:** Full documentation, architecture guide, and Render deployment configuration (`render.yaml`)

## Local Setup (Windows PowerShell)

1. **Create and activate a virtual environment:**

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. **Create your local `.env` file:**

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` and set a strong `SECRET_KEY`. Never commit `.env`.

4. **Initialize and seed the SQLite database (with clearly labeled fictional demo data):**

   ```powershell
   python scripts/init_db.py
   python scripts/seed_db.py
   ```

5. **Run the server:**

   ```powershell
   python run.py
   ```

   Open `http://127.0.0.1:5000` (status page) or `http://127.0.0.1:5000/health` (JSON health check).

6. **Run automated tests:**

   ```powershell
   pytest
   ```

## License

MIT — see [LICENSE](LICENSE).
