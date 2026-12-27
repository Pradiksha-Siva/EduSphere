"""Create one synthetic student in an explicitly selected non-production environment."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.exc import SQLAlchemyError

from account_utils import account_session, prompt_hash


def main():
    load_dotenv(Path(__file__).with_name(".env"))
    if os.getenv("APP_ENV", "").strip().lower() not in {"development", "test"}:
        raise SystemExit("Test accounts require APP_ENV=development or test.")

    from models import Student

    password_hash = prompt_hash()
    try:
        with account_session() as session:
            session.add(Student(
                register_no="TEST-SYNTHETIC-001",
                first_name="Synthetic",
                last_name="TestStudent",
                email="student-001@example.invalid",
                year=1,
                semester=1,
                section="TEST",
                password_hash=password_hash,
            ))
            session.commit()
    except SQLAlchemyError:
        raise SystemExit("Test account creation failed. Check configuration and duplicates.") from None
    print("Synthetic test account created.")


if __name__ == "__main__":
    main()
