from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки бота из переменных окружения или файла .env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    token: str
    admin_id: int
    ai_gateway_api_key: str | None = None
    data_dir: Path = Path("data")


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as e:
        problems = ", ".join(
            f"{'/'.join(str(p) for p in err['loc']).upper()} ({err['msg']})" for err in e.errors()
        )
        raise SystemExit(f"Ошибка конфигурации: проверь .env. Проблемные переменные: {problems}") from None
