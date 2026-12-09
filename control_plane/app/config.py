from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class ControlSettings(BaseSettings):
    control_database_url: str = "sqlite:///./data/control_plane.db"
    control_admin_token: str = "dev-control-token"
    control_license_private_key: str = ""
    control_license_public_key: str = ""
    control_data_dir: str = "./data/control_plane"
    control_cors_origins: str = "http://localhost:5180"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.control_cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> ControlSettings:
    return ControlSettings()