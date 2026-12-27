# CampusConnect — Smart Student Ecosystem

CampusConnect is a full-stack Flask application that brings internship
discovery, application tracking, hackathon teams, study resources, college
events, moderation, and privacy-aware career guidance together for students.
It is built with a responsive purple interface, accessible navigation, and
light/dark themes.

> **Current Status:** Phases 0–7 are implemented. Render configuration is
> prepared for review; no cloud service has been created or deployed.

## Portfolio overview

- **Backend:** Python, Flask application factory, SQLAlchemy, Flask-Login,
  Flask-WTF/CSRF, Flask-Limiter, and Alembic migrations.
- **Data:** SQLite for local development; PostgreSQL support for hosted
  environments.
- **Frontend:** Server-rendered Jinja templates, Bootstrap 5, Bootstrap
  Icons, Chart.js, custom responsive CSS, and dark mode.
- **AI:** Optional Gemini integration with per-request consent, minimized
  context, sanitized Markdown, and a fully local fallback.
- **Quality:** Automated regression/security tests and GitHub Actions CI.

See the [architecture guide](docs/architecture.md) for component, data-flow,
relationship, and security diagrams. The [deployment guide](docs/deployment.md)
covers environment setup, migrations, backups, recovery, and hosting limits.

## Implemented (Phases 0–7)

### Phase 0 — Foundation & Database
- Flask application factory (`create_app`) in `app/__init__.py`
- Environment-based configuration classes (`DevelopmentConfig`, `TestingConfig`, `ProductionConfig`) in `app/config.py`
- Shared Flask extensions (`db`, `login_manager`, `csrf`) in `app/extensions.py`
- Eleven relational SQLAlchemy models with foreign keys, check constraints, unique constraints, and UTC timestamps in `app/models/`
- SQLite foreign key enforcement (`PRAGMA foreign_keys=ON`)
- Database initialization script (`scripts/init_db.py`) and idempotent demo seed script (`scripts/seed_db.py`, blocked in production)
- GitHub Actions CI workflow (`.github/workflows/ci.yml`)

### Phase 1 — Homepage, Auth, Profile & Dashboard
- Modern responsive homepage (`/`) with live database snapshot counts
- Student registration (`/auth/register`) with server-side validation, duplicate email protection, Werkzeug password hashing, and forced `student` role
- Secure login (`/auth/login`) with generic error messages, inactive-account check, open-redirect protection, and CSRF-protected POST logout (`/auth/logout`)
- Student profile view (`/profile/`), edit (`/profile/edit`) with safe `http`/`https` URL validation, profile completion meter, and full skills CRUD (`/profile/skills/...`) with ownership checks
- Personalized student dashboard (`/dashboard/`) powered by real database records: KPI cards, Chart.js application breakdown chart, saved internships (`[DEMO]`), upcoming deadlines, teams, upcoming events (`[SAMPLE]`), and notifications with mark-read controls
- Responsive Bootstrap 5 UI with purple/indigo accent palette, mobile offcanvas sidebar, light/dark theme toggle, accessible forms, empty states, loading states, and custom error pages (`400`/CSRF, `403`, `404`, `413`, `500`)

### Phase 2 — Internship Portal & Application Tracker
- Public internship browsing with keyword search, work mode, location, skill, stipend, deadline, sorting, and pagination filters; inactive listings are hidden from students.
- Deterministic skill matching and explainable recommendations use profile skills and common aliases, with no external AI service.
- CSRF-protected save/unsave and manual application tracking; expired listings cannot be newly marked Applied, and external applications remain the student's responsibility.
- Private application tracker with status analytics, deadline reminders, notes, applied/interview dates, and ownership-checked edit/delete actions.
- Admin-only internship listing create/edit/activate/deactivate routes with validated external URLs; deactivation preserves application history.
- SQLite migration helper preserves application rows while adding interview dates and expanded statuses.

### Phase 3 — Hackathon Team Finder
- Students can create and edit teams with an event name, description, required skills, maximum size, and recruiting availability; the leader is recorded as the first accepted member.
- Browse, search, skill-filter, and availability-filter teams; signed-in students see explainable profile-skill matches and can sort by match.
- Join requests include an optional message; leaders alone can accept or reject pending requests. Rejected requests may be resubmitted without creating duplicate membership rows.
- Role and ownership checks protect team management and requests; accepted-member capacity is checked before every request/accept and full teams stop recruiting.
- Team updates notify requesters, leader request counts appear in workspace navigation, and dashboard links surface a student's teams and the Team Finder.
- The existing `teams` and `team_members` schema already contains the required fields, so Phase 3 needs no database migration and preserves existing seeded teams and memberships.

### Phase 4 — Study Resources & College Events
- Authenticated students can upload PDF, Office, text/Markdown, image, or ZIP study materials with subject/semester metadata. Extensions, size, and file signatures are validated; opaque UUID filenames are stored outside `static/`.
- Uploads stay pending until an admin approves or rejects them. Students can track their submissions; decisions generate notifications. Only approved resources can be downloaded by signed-in users, with download counts and private no-store responses.
- Browse, search, and filter approved resources by subject and semester. Admin moderation is available from **Review Resources**.
- Browse published events by keyword, category, and upcoming/past date. Event pages show date, location, organizer, and validated registration links; unpublished drafts are hidden from students.
- Admins can create, edit, publish, and unpublish events. Fictional/sample events are explicitly labeled. Upcoming published events appear on the student dashboard.
- Resource review status is added with an idempotent SQLite migration; it preserves existing rows and maps legacy approved resources to `Approved` and other legacy rows to `Pending`. Events use the existing schema.

### Phase 5 — AI Career Assistant
- Authenticated students can request a profile-aware career roadmap, internship skill-gap guidance, interview practice, and relevant campus opportunities.
- Gemini uses the existing `google-genai` integration only when a key is configured and the student explicitly consents for that request. Only the question, skills, branch/semester, and selected public internship fields are sent; account identifiers, contact details, applications, private notes, resource records/files, and event records are excluded.
- Gemini output is labeled and rendered as sanitized Markdown; raw HTML, unsafe attributes, and unsafe URL schemes are stripped. Responses allow up to 2,048 output tokens, and truncated responses fall back to local guidance. Requests are size-bounded and timed out. Consent is reset after every submission; missing consent, provider errors, or a missing key use clearly labeled local guidance.
- Local guidance works without internet or a Gemini key. Internship cards use active, non-expired listings; resource cards use approved resources for the student's semester; event cards use published upcoming events. These recommendations come from the database, not generated listings.
- Prompts and conversation history are not stored. Phase 5 adds no database tables or migrations.

### Phase 6 — Security, Moderation & UI Polish
- Configurable Flask-Limiter request limits protect login, registration, AI requests, uploads, team join requests, reports, and admin review actions. Local in-memory storage requires no paid service; a branded `429` page explains when to retry.
- A server-authorized admin dashboard links existing management tools and the new moderation queue. Admins can filter and paginate reports, inspect details, dismiss/resolve them, and hide or restore content with an audit note.
- Authenticated students can report public teams, approved resources, active internships, and published events. Duplicate/self reports, invalid targets/actions, and unauthorized moderation are rejected.
- Reversible `is_moderated_hidden` flags prevent hidden items from public pages, searches, downloads, dashboards, team requests, and AI recommendations. Existing records default to visible.
- Adds a restrictive content-security policy with per-response script nonces, security headers, strong Flask-Login session protection, and existing global CSRF validation. Admin navigation and report controls use the existing responsive purple theme and dark mode.
- `scripts/migrate_phase6.py` safely adds the moderation flags and `content_reports` table to existing SQLite databases. Back up `instance/campusconnect.db` before applying it; it is additive, idempotent, and checks row counts, foreign keys, and SQLite integrity.

### Phase 7 — Documentation & Deployment Preparation
- Added architecture and deployment guides covering application boundaries, database relationships, Gemini privacy flow, production settings, migrations, backups, recovery, and troubleshooting.
- Added a PostgreSQL Alembic baseline for new databases. Existing SQLite migration scripts and local records are unchanged; the baseline is non-downgradeable to avoid accidental table deletion.
- Added a free-tier Render Blueprint using an external Neon PostgreSQL URL. Automatic deploys are off; no database is provisioned by the Blueprint.
- Added production validation for TLS-enabled PostgreSQL URLs, strong secrets, exact trusted hosts, HTTPS proxy headers, secure cookies, and HSTS.
- Added an interactive, one-time first-admin command with no built-in production password.
- Local uploads remain enabled. Hosted uploads are disabled until persistent private storage is configured.

See [deployment.md](docs/deployment.md) before any hosting setup. The documented free service is for a fictional portfolio demo, not production data.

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
   Gemini is optional: leave `GEMINI_API_KEY` blank to use local guidance. To try Gemini, configure an eligible Google AI Studio free-tier key and model in `.env`; the default model is `gemini-3.5-flash-lite`. Do not enable billing. Free-tier prompts may be used to improve Google's products, and the assistant asks for consent before each external request. Free model availability and quotas can change.

4. **Initialize and seed the SQLite database (fictional demo data):**

   ```powershell
   python scripts/init_db.py
   python scripts/migrate_phase2.py
   python scripts/migrate_phase4.py
   # Back up an existing instance/campusconnect.db before this upgrade.
   python scripts/migrate_phase6.py
   python scripts/seed_db.py
   ```

   Migrations are safe to rerun. Phase 2, 4, and 6 helpers are SQLite-only and preserve existing records; the Phase 6 migration leaves all existing content visible by default. Do not run demo seeding in production.

5. **Run the server:**

   ```powershell
   python run.py
   ```

   Open `http://127.0.0.1:5000` in your browser.

6. **Run automated tests:**

   ```powershell
   pytest
   ```

   CI is configured to validate the Render Blueprint, start Gunicorn on Linux,
   and test the PostgreSQL baseline against an isolated PostgreSQL service.

## Production and security notes

- Local SQLite data stays local. PostgreSQL migrations create a fresh schema;
  they do not transfer or modify the existing SQLite database.
- Store production secrets in the hosting provider's secret manager. Never
  commit `.env`, database files, backups, uploaded documents, or API keys.
- Render Free storage is ephemeral. Resource uploads are disabled by default
  in the supplied configuration; do not enable them without durable private
  storage.
- Gemini remains optional and requires explicit consent on each request. With
  no key or consent, the assistant uses local guidance.
- Free hosting can sleep, restart, and has limited availability. Do not use
  this portfolio setup for real student records.
- The PostgreSQL integration and Linux Gunicorn checks are configured in CI
  but were not executed from this local Windows environment. No deployment
  has been performed; see the deployment guide for the verification gate.

### Manual Phase 2 smoke test

1. Sign in as a student (`aarav.sharma@example.edu` / `StudentDemo123!`) and open `/internships/`.
2. Search `Python`, try work-mode/deadline/stipend filters, and inspect a listing's skill-match breakdown.
3. Save a listing, open `/applications/`, edit its status/notes/dates, and verify those details persist after refresh.
4. Mark an open listing as Applied; confirm the reminder says external applications must be submitted on the company site. Try an expired listing and confirm it is blocked.
5. Sign out and sign in as the seeded admin (`admin@campusconnect.local` / `ChangeMe123!`, unless `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` were configured). Create or edit a listing, then deactivate it and confirm its prior tracker record remains.

### Manual Phase 3 smoke test

1. Sign in as a student and open **Team Finder** or `/teams/`; create a team with an event, skills, and a maximum size of 2.
2. Sign in as another student, filter/search for the team, inspect the skill match, and send a join request with a message.
3. Sign back in as the leader, open the team from the dashboard/sidebar, and accept the request. The team should show full/closed and reject additional join requests.
4. Use another team or edit the maximum size to test rejection and rejected-request resubmission.
5. Confirm a non-owner receives `403` when attempting to edit or accept/reject requests for that team.

### Manual Phase 4 smoke test

1. Sign in as a student and open **Study Resources**. Upload a small valid `.txt` or PDF file with a title, subject, and semester. Confirm it appears under **My Uploads** as Pending, but is absent from the public library and cannot be downloaded.
2. Try an empty, unsupported, or renamed/mismatched file; confirm validation errors. A request larger than the configured 5 MB limit should show the branded `413` page.
3. Sign in as the seeded admin. Open **Review Resources**, approve the upload, then confirm it appears in the library and can be downloaded by a signed-in student. Verify its download count increments. Reject another submission and confirm it stays unavailable.
4. As an admin, create an event as an unpublished draft and confirm students cannot see its listing or detail page. Publish it, then search/filter by category and date; verify the registration link opens only an HTTP(S) URL.
5. Edit an event, unpublish it, and confirm it disappears from student listings/dashboard. Confirm upcoming published events link from the dashboard to their detail pages.
6. As a student, attempt an admin review or event-management URL and confirm access is denied. Submit an admin POST action without a CSRF token and confirm it is rejected.

### Manual Phase 5 smoke test

1. Sign in as a student, add at least one skill to the profile, and open `/assistant/` (or use **AI Career Assistant** in the sidebar).
2. With `GEMINI_API_KEY` blank, request a career roadmap and campus opportunities. Confirm the response is labeled **Local guidance**, works offline, and only shows eligible database-backed cards.
3. Try internship skill-gap and interview-practice modes with an active, non-expired internship. Confirm expired/inactive listings cannot be selected.
4. Request a three-month roadmap and verify it includes Week 1 through Week 12. Optionally configure an eligible free-tier Gemini key/model in `.env` and restart the app; submit with consent and confirm **Gemini-generated** labeling and formatted Markdown. Leave consent unchecked and confirm the result stays local.
5. Temporarily simulate provider failure (for example, disconnect the network) and confirm local guidance appears. Confirm names, email, bio, application history, and private resources are not sent in provider context, and the API key never appears in the browser.
6. Confirm unsafe HTML/attributes and `javascript:` links in generated Markdown are removed. Test a question over 500 characters and a request exceeding the assistant's byte limit; both must be rejected. Test on mobile width and in dark mode.

### Manual Phase 6 smoke test

1. Back up the local database before upgrading. Run `python scripts/migrate_phase6.py`; verify it reports completion and that all prior teams, resources, internships, events, and student records remain.
2. As two students, create or locate public teams, approved resources, active internships, and published events. Submit one report per target; try submitting a duplicate and a report against your own item.
3. Sign in as the admin and open `/admin/`. Open **Moderation queue** (`/admin/reports`), filter by type/status, page through results, and inspect a report. Resolve or dismiss one report.
4. For a separate report, choose **Resolve and hide content**. Sign in as a student and verify the item is absent from search/listing, detail URLs, student dashboards and AI recommendations; verify hidden resource download returns `404`. Return as admin, filter to Resolved, and restore it.
5. Confirm students receive `403` at `/admin/`, cannot perform moderation actions, and cannot submit without a valid CSRF token. Repeatedly submit a configured limited action to verify the branded `429` page.
6. Test at desktop and narrow mobile widths. Toggle dark mode, verify the sidebar/offcanvas menu, accessible report labels, pagination, and escaped report text.
7. Set optional environment limits such as `RATE_LIMIT_LOGIN=5 per minute` and `RATE_LIMIT_REPORT=5 per hour` in `.env`. They use process-local memory and reset when the app restarts; do not use them as shared multi-worker production storage.

### Manual Phase 7 smoke test

1. Follow [deployment.md](docs/deployment.md) to configure an isolated,
   empty PostgreSQL database; do not point it at the local SQLite database.
2. Run `flask --app app:create_app db upgrade` twice and verify the recorded
   Alembic revision remains current. The baseline intentionally has no
   destructive downgrade.
3. Run `python scripts/create_admin.py --email admin@example.edu --name "CampusConnect Admin"`
   in a trusted production environment. Confirm it prompts securely, refuses
   weak passwords, and refuses a second administrator.
4. Start the production WSGI command from `render.yaml` on Linux and verify
   `/health` reports phase 7 and database connectivity without exposing
   configuration values.
5. Confirm hosted resource uploads are unavailable until persistent private
   storage is explicitly configured. Check secure cookies, HTTPS behavior,
   dark mode, and mobile layout.

## License

MIT — see [LICENSE](LICENSE).
