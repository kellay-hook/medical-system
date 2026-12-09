from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "MedAgent Clinical Assistant"
    app_env: str = "dev"
    database_url: str = "sqlite:///./data/medagent.db"
    jwt_secret: str = "dev-secret-change-me-please-use-a-long-random-value"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 480
    seed_on_startup: bool = True
    cors_origins: str = "http://localhost:5173,http://localhost:5174,http://localhost:5175"

    qdrant_path: str = "./data/qdrant"
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_collection: str = "medical_knowledge"

    embedding_provider: str = "hash"
    embedding_model: str = "BAAI/bge-small-zh-v1.5"
    embedding_dim: int = 384

    llm_provider: str = "fake"
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "local"
    llm_model: str = "qwen2.5:14b"

    track_b_enabled: bool = True
    invitation_expiry_hours: int = 24
    patient_app_base_url: str = "http://localhost:5174/patient"
    data_dir: str = "./data"

    license_file: str = "./data/license.json"
    license_public_key: str = ""

    control_plane_admin_token: str = "dev-control-token"
    control_database_url: str = "sqlite:///./data/control_plane.db"
    control_license_private_key: str = ""
    control_license_public_key: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()