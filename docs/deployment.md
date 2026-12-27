# Deployment and Operations

This guide prepares CampusConnect for a **manual, no-cost portfolio deployment**.
The repository includes a Render Blueprint, but this project has not been
deployed and does not create cloud services. Do not add billing or migrate
personal/local data as part of setup.

## Supported deployment shape

- Render Free Python web service running Gunicorn.
- External PostgreSQL database, with Neon Free as the documented option.
- TLS required for the database connection.
- `RESOURCE_UPLOADS_ENABLED=false` until persistent private file storage exists.
- Optional Gemini API key; the local assistant remains functional without it.

The Render Free filesystem is ephemeral. Its service may sleep and cold-start;
it must not host SQLite production data or resource uploads. Render's free
PostgreSQL expires and has no backups, so the Blueprint intentionally does not
provision it. Neon Free currently advertises a permanent no-credit-card plan,
but it is intended for prototypes and has usage limits. Provider plans and
limits can change; check current official terms before use.

## Environment variables

| Variable | Required | Purpose |
| --- | --- | --- |
| `FLASK_ENV` | Yes | Set to `production` on the hosted service. |
| `SECRET_KEY` | Yes | Strong random secret; Render Blueprint generates one. Never reuse the development or demo key. |
| `DATABASE_URL` | Yes | PostgreSQL URL from the external database, with `sslmode=require` or stronger. The app selects the `psycopg` driver. |
| `TRUSTED_HOSTS` | Yes | Comma-separated hostnames served by this deployment. Update it if the Render service name or custom domain changes. |
| `RESOURCE_UPLOADS_ENABLED` | Yes | Render Blueprint sets `false`; keep disabled without persistent file storage. |
| `RESOURCE_UPLOADS_PERSISTENT` | Conditional | Must be `true` only when the configured upload directory is on durable private storage. |
| `UPLOAD_FOLDER` | No | Local/private upload directory; production uploads are disabled regardless unless durable storage is explicitly configured. |
| `GEMINI_API_KEY` | No | Optional secret for consent-based Gemini requests. Leave unset for local guidance. |
| `GEMINI_MODEL` | No | Optional model override; defaults to the documented free-tier model. |
| `RATE_LIMIT_*` | No | Optional per-action overrides; the default limiter is process-local memory. |
| `MAX_UPLOAD_MB` | No | Local upload request limit; defaults to 5 MB. |

Do not put secret values in `render.yaml`, source control, screenshots, issue
reports, or command output. Configure the database URL and optional Gemini key
through the hosting provider's secret/environment UI. The `.env` file is local
only and is excluded from Git.

## Local development

Use the Windows PowerShell steps in the [README](../README.md). Local
development defaults to SQLite and enables private local uploads. Existing
SQLite migrations remain the supported local upgrade path:

```powershell
python scripts/init_db.py
python scripts/migrate_phase2.py
python scripts/migrate_phase4.py
python scripts/migrate_phase6.py
```

Back up `instance/campusconnect.db` before applying a local migration. These
SQLite scripts are not the PostgreSQL deployment migration tool.

## PostgreSQL schema setup

The Alembic baseline creates the current Phase 0–6 schema in a **new,
empty PostgreSQL database**. It does not import or touch the local SQLite
database. Apply migrations from a trusted operator environment after setting
`FLASK_ENV=production`, `DATABASE_URL`, `SECRET_KEY`, and `TRUSTED_HOSTS`:

```shell
flask --app app:create_app db upgrade
```

The same upgrade command can be rerun; Alembic records the applied revision.
The baseline intentionally refuses downgrade because dropping its tables
would destroy application data. Future schema changes should be new,
reviewed Alembic revisions. Never run `db.create_all()` or demo seeding as a
production migration substitute.

If a future deployment needs existing records, first create and verify a
separate backup and plan an explicit SQLite-to-PostgreSQL import. That import
is not implemented here. The ignored local database, user records, and
uploaded file bytes are never automatically transferred.

## First administrator

After the schema migration, create the first production administrator from a
trusted shell with production environment variables configured:

```shell
python scripts/create_admin.py --email admin@example.edu --name "CampusConnect Admin"
```

The script prompts twice for a password (minimum 16 characters), refuses to
run outside production, refuses to promote an existing account, and permits
only the first administrator. Do not pass a password as an argument or store
one in shell history. Demo seeding and its documented sample credentials are
for local testing only.

## Backups and recovery

1. Use the PostgreSQL provider's supported backup/export procedure before
   applying a future migration or making operational changes.
2. Confirm the backup is restorable in an isolated database; retain its
   timestamp, provider, and schema revision in a private operations record.
3. Apply a reviewed migration to a staging/empty database first. Confirm the
   alembic revision, row counts, constraints, and application health.
4. If recovery is required, restore into a separate database first, verify
   records and auth, then change `DATABASE_URL` through the service secrets
   interface. Do not overwrite the existing SQLite database.
5. Re-run `/health` and the student/admin smoke tests after a restore.

The free Render web service and free Neon plan do not provide production-grade
availability or backup guarantees. Keep any portfolio deployment fictional
and disposable.

## Health, logs, and troubleshooting

- `GET /health` returns only application phase and database connectivity
  status; it does not include the database URL, credentials, or exception
  text. A failed database check returns HTTP 503.
- A Render boot failure commonly means `TRUSTED_HOSTS`, `SECRET_KEY`, or
  `DATABASE_URL` is missing/invalid, or PostgreSQL TLS is not enabled.
- Set `DATABASE_URL` with `sslmode=require` or stronger. Do not remove TLS to
  work around a connection failure.
- A migration error should be diagnosed from its sanitized migration output.
  Back up first; do not reset or recreate a database containing records.
- Upload links are hidden and `/resources/upload` returns 404 while hosted
  uploads are disabled. This is expected until durable private storage is
  configured.
- A free web service may take about a minute to wake after inactivity. This
  cold start is a hosting limitation, not an application failure.
- Gemini errors fall back to local guidance. Check configuration and provider
  availability without logging or exposing the API key.
- Memory-backed rate limits reset on process restart and are not shared across
  instances; this configuration is for a single-instance demo.

## Manual deployment smoke test (not yet executed)

1. Confirm CI passes, create a new empty Neon database, and configure the
   Render service's secrets. Do not use personal or existing local data.
2. Review `render.yaml` and create the Render service manually; do not enable
   billing. The Blueprint has automatic deploys turned off.
3. Apply the PostgreSQL migration, then run the first-admin script.
4. Open `/health`; verify phase 7 and database `connected`.
5. Register a fictional student, test profile, internship, team, event, and
   moderation workflows; verify admin-only access.
6. Verify uploads remain unavailable, the assistant works without a Gemini
   key, and consent is required if an optional key is configured.
7. Check mobile layout, dark mode, secure cookies, TLS, and that logs/HTML do
   not contain secrets.
