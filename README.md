# CampusConnect — Smart Student Ecosystem

CampusConnect is a beginner-friendly, modular Flask web application designed to help college students manage internships, hackathon teams, academic resources, college events, and career guidance in one place.

> **Current Status:** Phases 0–2 are complete. Phases 3–7 remain planned.

## Implemented (Phases 0–2)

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

### Phase 2 — Internship Portal & Application Tracker
- Public internship browsing with keyword search, work mode, location, skill, stipend, deadline, sorting, and pagination filters; inactive listings are hidden from students.
- Deterministic skill matching and explainable recommendations use profile skills and common aliases, with no external AI service.
- CSRF-protected save/unsave and manual application tracking; expired listings cannot be newly marked Applied, and external applications remain the student's responsibility.
- Private application tracker with status analytics, deadline reminders, notes, applied/interview dates, and ownership-checked edit/delete actions.
- Admin-only internship listing create/edit/activate/deactivate routes with validated external URLs; deactivation preserves application history.
- SQLite migration helper preserves application rows while adding interview dates and expanded statuses.

## Planned (Phases 3–7)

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
   python scripts/migrate_phase2.py
   python scripts/seed_db.py
   ```

   The migration is safe to rerun and is a no-op on a current schema. Run it when upgrading a Phase 0/1 local database.

5. **Run the server:**

   ```powershell
   python run.py
   ```

   Open `http://127.0.0.1:5000` in your browser.

6. **Run automated tests:**

   ```powershell
   pytest
   ```

### Manual Phase 2 smoke test

1. Sign in as a student (`aarav.sharma@example.edu` / `StudentDemo123!`) and open `/internships/`.
2. Search `Python`, try work-mode/deadline/stipend filters, and inspect a listing's skill-match breakdown.
3. Save a listing, open `/applications/`, edit its status/notes/dates, and verify those details persist after refresh.
4. Mark an open listing as Applied; confirm the reminder says external applications must be submitted on the company site. Try an expired listing and confirm it is blocked.
5. Sign out and sign in as the seeded admin (`admin@campusconnect.local` / `ChangeMe123!`, unless `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` were configured). Create or edit a listing, then deactivate it and confirm its prior tracker record remains.

## License

MIT — see [LICENSE](LICENSE).
