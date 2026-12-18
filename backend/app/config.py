from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    app_env: str = "dev"
    database_url: str = "sqlite:///./krishi.db"
    llm_provider: str = "mock"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    stt_provider: str = "mock"
    tts_provider: str = "mock"
    sms_provider: str = "mock"
    telephony_provider: str = "mock"
    fruits_provider: str = "mock"
    enable_real_calls: bool = False
    enable_whatsapp_webhook: bool = False
    retrieval_confidence_min: float = 0.35
    weekly_message_cap: int = 3
    quiet_hours: str = "20:00-08:00"
    officer_user: str = "officer"
    officer_password: str = "change-me"
    demo_fallback_seconds: int = 5
    retention_days: int = 365

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def root_dir(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @property
    def data_dir(self) -> Path:
        return self.root_dir / "data"

    @property
    def schemes_dir(self) -> Path:
        return self.data_dir / "schemes"

    @property
    def docs_dir(self) -> Path:
        return self.data_dir / "docs"

    @property
    def synthetic_dir(self) -> Path:
        return self.data_dir / "synthetic"

    @property
    def training_dir(self) -> Path:
        return self.data_dir / "training"

    @property
    def media_dir(self) -> Path:
        path = self.data_dir / "media"
        path.mkdir(parents=True, exist_ok=True)
        return path


settings = AppSettings()
