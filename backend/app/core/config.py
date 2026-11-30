from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "EdgeCrop"
    environment: str = "development"
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "edgecrop"
    db_user: str = "edgecrop"
    db_password: SecretStr
    inference_worker_url: str = "http://127.0.0.1:8001"
    inference_worker_connect_timeout: float = Field(default=2.0, gt=0, le=30)
    inference_worker_read_timeout: float = Field(default=60.0, gt=0, le=300)
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174,"
        "http://localhost:5175,http://127.0.0.1:5175"
    )
    jwt_secret_key: SecretStr | None = None
    jwt_access_token_minutes: int = Field(default=30, gt=0, le=1440)

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


settings = Settings()
