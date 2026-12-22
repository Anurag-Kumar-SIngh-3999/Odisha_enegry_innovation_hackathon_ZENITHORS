import argparse
import getpass
import re
import sys

from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.database.connection import SessionLocal
from app.models.user import User, UserRole


def create_admin() -> int:
    email = input("Administrator email: ").strip().lower()
    full_name = input("Administrator full name: ").strip()
    password = getpass.getpass("Administrator password: ")
    confirmation = getpass.getpass("Confirm password: ")

    if len(email) > 255 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        print("A valid email address is required.", file=sys.stderr)
        return 2
    if not full_name or len(full_name) > 150:
        print("Full name must be between 1 and 150 characters.", file=sys.stderr)
        return 2
    if not 12 <= len(password) <= 1024:
        print("Use an administrator password between 12 and 1024 characters.", file=sys.stderr)
        return 2
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
        return 2

    with SessionLocal() as db:
        if db.query(User.id).filter(User.email == email).first():
            print("A user with that email already exists.", file=sys.stderr)
            return 1
        db.add(
            User(
                full_name=full_name,
                email=email,
                hashed_password=hash_password(password),
                role=UserRole.ADMIN,
                is_active=True,
            )
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            print("A user with that email already exists.", file=sys.stderr)
            return 1
    print(f"Administrator account created for {email}.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="GRIDWISE administrative setup tools")
    parser.add_argument("command", choices=["create-admin"])
    args = parser.parse_args()
    if args.command == "create-admin":
        return create_admin()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
