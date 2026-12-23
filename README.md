# CampusConnect — Smart Student Ecosystem

CampusConnect is a beginner-friendly, modular Flask web application designed to help college students manage internships, hackathon teams, academic resources, college events, and career guidance in one place.

> **Current Status:** Phase 0 and Phase 1 complete. Phases 2–7 are planned and clearly labeled as upcoming.

## Implemented (Phases 0–1)

### Phase 0 — Foundation & Database
- Flask application factory (`create_app`) in `app/__init__.py`
- Environment-based configuration classes (`DevelopmentConfig`, `TestingConfig`, `ProductionConfig`) in `app/config.py`
- Shared Flask extensions (`db`, `login_manager`, `csrf`) in `app/extensions.py`
- Ten relational SQLAlchemy models with foreign keys, check constraints, unique constraints, and UTC timestamps in `app/models/`
- SQLite foreign key enforcement (`PRAGMA foreign_keys=ON`)
- Database initialization script (`scripts/init_db.py`) and idempotent demo seed script (`scripts/seed_db.py`, blocked in production)
- GitHub Actions CI workflow (`.github/workflows/ci.yml`)

### Phase 1 — Homepage, Auth, Profile & Dashboard
- Modern responsive homepage (`/`) with live database snapshot counts
- Student registration (`/auth/register`) with server-side validation, duplicate email protection, Werkzeug password hashing, and forced `student` role
- Secure login (`/auth/login`) with generic error messages, inactive-account check, open-redirect protection, and CSRF-protected POST logout (`/auth/logout`)
- Student profile view (`/profile/`), edit (`/profile/edit`) with safe `http`/`https` URL validation, profile completion meter, and full skills CRUD (`/profile/skills/...`) with ownership checks
- Personalized student dashboard (`/dashboard/`) powered by real database records: KPI cards, Chart.js application breakdown chart, saved internships (`[DEMO]`), upcoming deadlines, teams, upcoming events (`[SAMPLE]`), and notifications with mark-read controls
- Responsive Bootstrap 5 UI with purple/indigo accent palette, mobile offcanvas sidebar, light/dark theme toggle, accessible forms, empty states, loading states, and custom error pages (`400`/CSRF, `403`, `404`, `500`)

## Planned (Phases 2–7)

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

3. **Create your local `.env` file (optional for local dev):**

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` and set a strong `SECRET_KEY`. Never commit `.env`.

4. **Initialize and seed the SQLite database (fictional demo data):**

   ```powershell
   python scripts/init_db.py
   python scripts/seed_db.py
   ```

5. **Run the server:**

   ```powershell
   python run.py
   ```

   Open `http://127.0.0.1:5000` in your browser.

6. **Run automated tests:**

   ```powershell
   pytest
   ```

## License

MIT — see [LICENSE](LICENSE).
