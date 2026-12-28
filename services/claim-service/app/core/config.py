import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings:
    SERVICE_NAME = "claim-service"
    JWT_SECRET = os.getenv("JWT_SECRET", "dev-campus-lost-found-change-me")
    JWT_ALGORITHM = "HS256"
    DB_PATH = os.getenv("CLAIM_DB_PATH", str(BASE_DIR / "claims.db"))
    USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://127.0.0.1:8001")
    ITEM_SERVICE_URL = os.getenv("ITEM_SERVICE_URL", "http://127.0.0.1:8002")
    SERVICE_API_KEY = os.getenv("SERVICE_API_KEY", "dev-service-key")


settings = Settings()
