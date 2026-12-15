"""Admin commands run from your own terminal, never over HTTP.

Usage: uv run python -m app.cli make-admin you@example.com
       uv run python -m app.cli seed
"""

import argparse
import sys

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import new_session
from app.models import User, UserRole
from app.seed_problems import add_seed_problems


def make_admin(db: Session, email: str) -> bool:
    """Promote an existing user. Returns False if no account has that email."""
    user = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    if user is None:
        return False
    user.role = UserRole.ADMIN
    db.commit()
    return True


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("make-admin").add_argument("email")
    commands.add_parser("seed")
    args = parser.parse_args()

    with new_session() as db:
        if args.command == "seed":
            added = add_seed_problems(db)
            print(f"Added {len(added)} problems." if added else "Nothing to add.")
            return
        if not make_admin(db, args.email):
            sys.exit(f"No user with email {args.email!r}. Sign up first.")
    print(f"{args.email} is now an admin.")


if __name__ == "__main__":
    main()
