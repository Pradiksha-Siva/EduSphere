import os
from urllib.parse import quote_plus

class Config:
    DEVELOPMENT = os.getenv("APP_ENV", "production").strip().lower() == "development"
    DEBUG = DEVELOPMENT and os.getenv("FLASK_DEBUG", "0") == "1"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = not DEVELOPMENT


    SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
    if not SECRET_KEY:
        raise RuntimeError("Set SECRET_KEY in the environment or local .env file.")

    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
    if MAX_UPLOAD_MB <= 0:
        raise ValueError("MAX_UPLOAD_MB must be positive.")
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024

    password = quote_plus(os.getenv("DB_PASSWORD", ""))

    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{os.getenv('DB_USER')}:{password}"
        f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT', '3306')}"
        f"/{os.getenv('DB_NAME')}"
    )

    # Enable only after verifying the additive period-attendance migration.
    PERIOD_ATTENDANCE_ENABLED = os.getenv("PERIOD_ATTENDANCE_ENABLED", "0") == "1"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
