import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


class Config:

    # Application
    APP_NAME = "TRUST OPS"
    APP_ENV = os.getenv("APP_ENV", "development")
    APP_HOST = os.getenv("APP_HOST", "127.0.0.1")
    APP_PORT = int(os.getenv("APP_PORT", "5000"))
    DEBUG = os.getenv("APP_DEBUG", "false").lower() == "true"

    # Project paths
    BASE_DIR = Path(__file__).resolve().parent

    INSTANCE_DIR = BASE_DIR / "instance"
    LOG_DIR = BASE_DIR / "logs"

    OFFICIAL_DIR = (
        BASE_DIR
        / "official"
        / "t04-real-information-board-public-v1"
    )

    # Database
    LIVE_DB_PATH = INSTANCE_DIR / "live.db"
    LAB_DIR = INSTANCE_DIR / "labs"

    # Cloud Database
    DB_BACKEND = os.getenv("DB_BACKEND", "sqlite").strip().lower()

    TURSO_DATABASE_URL = os.getenv("TURSO_DATABASE_URL")
    TURSO_AUTH_TOKEN = os.getenv("TURSO_AUTH_TOKEN")

    TURSO_CONNECT_TIMEOUT = 5.0
    TURSO_READ_TIMEOUT = 15.0

    # External API
    SIGNAL_ID = "cisa-kev"
    SOURCE_NAME = "CISA KEV"
    SOURCE_UNIT = "건"

    CISA_KEV_URL = (
        "https://www.cisa.gov/sites/default/files/feeds/"
        "known_exploited_vulnerabilities.json"
    )

    # API 요청 설정
    API_CONNECT_TIMEOUT = 3.0
    API_READ_TIMEOUT = 10.0

    # Timezone
    RECORD_TIMEZONE = "Asia/Seoul"

    # Security
    SECRET_KEY = os.getenv("SECRET_KEY")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = APP_ENV == "production"