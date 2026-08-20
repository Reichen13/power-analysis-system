"""Create the first local administrator without placing a password in source."""

import argparse
import getpass
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db
from app.models import User


def main():
    parser = argparse.ArgumentParser(description="Create a local administrator")
    parser.add_argument("--username", required=True)
    parser.add_argument("--display-name", default="系统管理员")
    args = parser.parse_args()

    password = getpass.getpass("New password (minimum 10 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        print("Passwords do not match.")
        return 1

    app = create_app()
    with app.app_context():
        if User.query.filter_by(username=args.username).first():
            print("Username already exists.")
            return 1
        user = User(
            username=args.username.strip(),
            display_name=args.display_name.strip(),
            role="admin",
            is_active=True,
        )
        try:
            user.set_password(password)
        except ValueError as error:
            print(error)
            return 1
        db.session.add(user)
        db.session.commit()
        print(f"Administrator created: {user.username}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
