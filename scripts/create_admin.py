"""Interactively create the first production administrator.

Run after applying database migrations with FLASK_ENV=production and the
production DATABASE_URL, SECRET_KEY, and TRUSTED_HOSTS configured.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def main() -> int:
    if os.getenv("FLASK_ENV", "").strip().lower() != "production":
        print(
            "Set FLASK_ENV=production and production environment secrets first.",
            file=sys.stderr,
        )
        return 2

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()

    password = getpass.getpass("New admin password (16+ characters): ")
    confirmation = getpass.getpass("Confirm admin password: ")
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
        return 2

    from app import create_app
    from app.services.admin_provisioning import create_first_admin

    try:
        app = create_app("production")
        with app.app_context():
            create_first_admin(args.email, args.name, password)
    except (ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        return 1
    except SQLAlchemyError:
        print(
            "Database operation failed. Verify the schema migration and "
            "connection settings.",
            file=sys.stderr,
        )
        return 1

    print("First administrator account created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
