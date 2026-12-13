from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    bot_token: str = ""
    telegram_bot_username: str = "GameZoneBot"
    public_mini_app_url: str = "http://localhost:5173"
    public_api_url: str = "http://localhost:8000"
    database_url: str = "sqlite+aiosqlite:///./gamezone.db"
    jwt_secret: str = "change-this-development-secret"
    jwt_algorithm: str = "HS256"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    dev_auth: bool = True
    redis_url: str = "redis://localhost:6379/0"

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()

