"""Generate a Werkzeug password hash without creating an account."""

from account_utils import export_hash


if __name__ == "__main__":
    export_hash()
