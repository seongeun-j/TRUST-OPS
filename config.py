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

    # External API
    CISA_KEV_URL = (
        "https://www.cisa.gov/sites/default/files/feeds/"
        "known_exploited_vulnerabilities.json"
    )

    # Timezone
    RECORD_TIMEZONE = "Asia/Seoul"