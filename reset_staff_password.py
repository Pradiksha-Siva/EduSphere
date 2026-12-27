"""Interactively reset a single staff password by staff ID."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.exc import SQLAlchemyError

from account_utils import account_session, prompt_hash


def main():
    # Load the staff ID
    try:
        staff_id = int(input("Staff ID: "))
    except (ValueError, EOFError):
        raise SystemExit("A positive staff ID is required.") from None

    if staff_id <= 0:
        raise SystemExit("A positive staff ID is required.")

    # Load local environment configuration
    load_dotenv(Path(__file__).with_name(".env"))

    # Restrict password resets to development and test environments
    if os.getenv("APP_ENV", "").strip().lower() not in {"development", "test"}:
        raise SystemExit(
            "Password reset is restricted to development/test environments."
        )

    from models import Staff

    try:
        with account_session() as session:
            staff = session.get(Staff, staff_id)

            if staff is None:
                raise SystemExit("Staff account not found.")

            # Require explicit confirmation
            confirmation = input(
                f"Reset staff ID {staff_id}? Type RESET to confirm: "
            )

            if confirmation != "RESET":
                raise SystemExit("Reset cancelled.")

            # Securely request and hash the new password
            staff.password_hash = prompt_hash()
            session.commit()

    except SQLAlchemyError:
        raise SystemExit(
            "Password reset failed. Check database configuration."
        ) from None

    print("Staff password updated.")


if __name__ == "__main__":
    main()
