from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized runtime settings for the digital twin EMS prototype."""

    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    app_env: str = 'dev'
    api_host: str = '127.0.0.1'
    api_port: int = 8000
    sqlite_path: str = './data/processed/ems_twin.db'
    cors_origins: str = 'http://localhost:5173'
    prediction_horizon: int = 6
    loop_interval_seconds: int = 5
    default_total_beds: int = 460


settings = Settings()
