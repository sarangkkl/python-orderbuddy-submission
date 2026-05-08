from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    APP_NAME: str = "OrderBuddy"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"

    # MongoDB
    MONGO_URI: str = "mongodb://localhost:27017"
    MONGO_DB_NAME: str = "orderbuddy"

    # CORS
    CORS_ORIGINS: list[str] = ["*"]

    # Pagination
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100

    # Payment Gateway
    PAYMENT_GATEWAY_URL: str = "https://api.emergepay-sandbox.chargeitpro.com/virtualterminal/v1"
    PAYMENT_GATEWAY_TIMEOUT: float = 5.0
    PAYMENT_RETRY_MAX_ATTEMPTS: int = 3
    PAYMENT_CIRCUIT_BREAKER_THRESHOLD: int = 5
    PAYMENT_CIRCUIT_BREAKER_RECOVERY_TIMEOUT: float = 30.0


def get_settings() -> Settings:
    return Settings()
