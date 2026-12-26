"""Safe operator CLI to bootstrap a College and promote an existing user to Admin.

Usage (from backend/ directory with .venv activated):
    python scripts/promote_admin.py --email admin@college.edu --college-code DEMO-CS --college-name "Demo Engineering College"

No hardcoded passwords or public admin registration endpoints exist in PlacementPath.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from dotenv import load_dotenv
from sqlalchemy import select

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
load_dotenv(BACKEND_DIR / ".env")

from app.database import SessionLocal, engine  # noqa: E402
import app.models  # noqa: E402, F401
from app.models.college import AuditLog, College  # noqa: E402
from app.models.user import User  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap college admin safely via local CLI.")
    parser.add_argument("--email", required=True, help="Registered user email to promote")
    parser.add_argument("--college-code", required=True, help="Unique college code (e.g. DEMO-ENG)")
    parser.add_argument("--college-name", required=True, help="Display name of the college")
    parser.add_argument("--domain", default=None, help="Optional college email domain")
    args = parser.parse_args()

    assert engine is not None, "DATABASE_URL is not configured."
    db = SessionLocal(bind=engine)
    try:
        user = db.scalar(select(User).where(User.email == args.email.strip().lower()))
        if user is None:
            raise SystemExit(f"Error: no registered user found with email {args.email!r}.")

        code = args.college_code.strip().upper()
        college = db.scalar(select(College).where(College.code == code))
        if college is None:
            college = College(
                name=args.college_name.strip(),
                code=code,
                domain=args.domain.strip() if args.domain else None,
            )
            db.add(college)
            db.flush()

        prev_role = user.role
        user.role = "admin"
        user.college_id = college.id
        db.add(
            AuditLog(
                college_id=college.id,
                actor_user_id=user.id,
                actor_email=user.email,
                actor_role="admin",
                action="cli_bootstrap_admin",
                target_type="user",
                target_id=str(user.id),
                details={"previous_role": prev_role, "college_code": college.code},
            )
        )
        db.commit()
        print(f"Promoted {user.email} to admin of {college.name} ({college.code}, id={college.id}).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
