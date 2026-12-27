"""Shared CLI helpers. Importing this module never opens a database."""

import getpass
import sys
import warnings
from contextlib import contextmanager

from werkzeug.security import generate_password_hash


def prompt_hash():
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("New password: ")
            if not password.strip() or password != getpass.getpass("Confirm password: "):
                raise SystemExit("A nonempty matching password is required.")
    except (getpass.GetPassWarning, EOFError, KeyboardInterrupt):
        raise SystemExit("Secure password entry unavailable or cancelled.") from None
    return generate_password_hash(password)


def export_hash():
    if sys.stdout.isatty():
        raise SystemExit("Pipe the hash to a trusted consumer outside the repository.")
    sys.stdout.write(prompt_hash() + "\n")


@contextmanager
def account_session():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from config import Config

    engine = create_engine(Config.SQLALCHEMY_DATABASE_URI, hide_parameters=True)
    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()
