from pydantic_settings import BaseSettings, SettingsConfigDict


class SgsSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SGS_", env_file=".env", env_file_encoding="utf-8", extra="ignore")

    entity_id: str = ""
    grid_relationship_id: str = ""
    activity_id: str = ""
    action_reliable: str = ""
    action_unreliable: str = ""
    field_ids: dict[str, str] = {}
    decimal_separator: str = "."

    def field_id(self, key: str) -> str:
        return self.field_ids.get(key, key)
