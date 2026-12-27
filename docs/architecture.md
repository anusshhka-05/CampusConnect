# CampusConnect Architecture

CampusConnect is a server-rendered Flask application for student career,
collaboration, academic-resource, and campus-event workflows. The architecture
keeps the local SQLite workflow and optional AI provider independent of the
production PostgreSQL deployment.

## System components

```mermaid
flowchart LR
    Browser[Student or administrator browser]
    Proxy[HTTPS reverse proxy]
    WSGI[Gunicorn WSGI server]
    Flask[Flask application factory]
    Routes[Blueprint routes and forms]
    Services[Matching, moderation, resource and assistant services]
    DB[(SQLAlchemy database)]
    Files[(Private local upload directory)]
    Gemini[Optional Gemini API]

    Browser -->|HTTPS, CSRF-protected forms| Proxy
    Proxy -->|trusted forwarded headers| WSGI
    WSGI --> Flask
    Flask --> Routes
    Routes --> Services
    Services --> DB
    Routes -->|authenticated downloads| Files
    Services -->|only when key and per-request consent are present| Gemini
    Gemini -->|sanitized Markdown response| Services
```

The reverse proxy is a deployment boundary. Production trusts one proxy hop
for client, host, and HTTPS scheme headers; host validation remains restricted
to configured names. Local development does not enable proxy-header handling.

## Application and request flow

`create_app()` loads the selected configuration, validates production
requirements, initializes SQLAlchemy, Flask-Login, CSRF, rate limiting, and
Flask-Migrate, then registers feature blueprints. Gunicorn imports this factory
in a hosted environment; `run.py` remains the local development entry point.

Routes validate form/input data and enforce authentication, role, ownership,
CSRF, and rate-limit checks before calling focused services. Jinja templates
escape user-authored text. Uploaded files are private and downloads pass
through an authenticated route; public static URLs are not used for uploads.

## Data model

```mermaid
erDiagram
    users ||--o{ user_skills : has
    skills ||--o{ user_skills : assigned
    users ||--o{ applications : tracks
    internships ||--o{ applications : receives
    users ||--o{ teams : owns
    users ||--o{ team_members : joins
    teams ||--o{ team_members : includes
    users ||--o{ resources : uploads
    users ||--o{ events : creates
    users ||--o{ notifications : receives
    users ||--o{ content_reports : reports_or_reviews
```

The canonical table constraints, foreign keys, indexes, and migration
compatibility notes are in [database_schema.md](database_schema.md). SQLite
remains the local default. A fresh PostgreSQL deployment is created with the
versioned Alembic baseline. Existing local SQLite data is not read, copied, or
modified by that PostgreSQL migration.

## Feature boundaries

| Area | Main responsibilities |
| --- | --- |
| Authentication/profile | Student registration, login, profiles, skills, and sessions |
| Internships/applications | Listing visibility, skill matching, saved items, and private tracking |
| Teams | Team discovery, skill matches, membership requests, and leader actions |
| Resources/events | Private study uploads and review; published event discovery |
| Moderation | Reports, admin queue, reversible content hiding, and audit fields |
| Assistant | Database-backed eligible recommendations, optional Gemini guidance, and offline fallback |

The student dashboard composes authenticated database data but does not bypass
the feature-level visibility and authorization rules.

## Security and privacy boundaries

```mermaid
flowchart TD
    Client[Untrusted client input]
    Session[Secure session and CSRF boundary]
    Auth[Role, ownership, and visibility checks]
    Validate[Server-side validation and rate limits]
    App[Feature routes and services]
    Store[(Database and private uploads)]
    Consent{Explicit Gemini consent for this request?}
    Minimize[Minimize question, skills, branch/semester, selected public listing]
    Local[Local guidance and database recommendations]
    Provider[Gemini API]
    Sanitize[Sanitize Markdown before rendering]

    Client --> Session --> Validate --> Auth --> App
    App --> Store
    App --> Consent
    Consent -->|No key or no consent| Local
    Consent -->|Yes| Minimize --> Provider --> Sanitize
    Sanitize --> Client
    Local --> Client
```

- Passwords are stored as Werkzeug hashes; session cookies are HTTP-only,
  SameSite, and secure in production.
- Production requires a strong environment-provided secret, PostgreSQL over
  TLS, and configured trusted hosts. TLS termination is expected at the host's
  HTTPS proxy.
- CSRF, role/ownership checks, request limits, secure headers, and hidden
  content filters apply to server routes and database recommendations.
- Gemini remains optional. The application does not persist prompts or
  responses, does not send contact identifiers or private application notes,
  and requires consent separately for every external request.
- Environment secrets are not committed. Demo seeding is refused in
  production; first-admin creation is an explicit, interactive operation.

## Storage and deployment boundary

Local resource uploads stay under the private `instance/uploads` directory.
Render's free web service has ephemeral filesystem storage, so the supplied
Render configuration disables uploads. Do not enable hosted uploads unless a
persistent storage volume is actually configured and
`RESOURCE_UPLOADS_PERSISTENT=true` is set. This phase does not add external
object storage.

Render deployment uses a free web service and a separately configured Neon
PostgreSQL URL. The Blueprint does not provision a database, seed accounts,
run migrations automatically, or deploy on every commit. See
[deployment.md](deployment.md) for setup, migration, backup, and recovery
instructions.
