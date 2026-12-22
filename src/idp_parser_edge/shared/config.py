import json
import os
from functools import cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.idp_parser_edge.shared.domain.document import DocumentType


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    log_level: str = "INFO"

    auth_secret: SecretStr = Field(..., min_length=32)
    auth_admin_secret: SecretStr = Field(..., min_length=32)
    auth_token_ttl_minutes: int = 60

    redis_url: str = "redis://localhost:6379/0"
    job_ttl_days: int = 30
    job_lock_ttl_seconds: int = 360

    job_queue: Literal["background", "sns"] = "background"
    sns_topic_arn: str = ""

    aws_region: str = "sa-east-1"
    aws_profile: str | None = None
    bedrock_model: str = "anthropic.claude-opus-5-5"
    bedrock_fallback_model: str = "anthropic.claude-opus-4-8"
    bedrock_effort: Literal["low", "medium", "high", "xhigh", "max"] = "low"

    se_base_url: str = ""
    se_ws_path: str = "/apigateway/se/ws"
    se_token: SecretStr = SecretStr("")
    se_timeout_seconds: float = 60.0
    se_dry_run: bool = True
    se_user_id: str = ""

    se_file_table_id: str = ""
    se_file_table_filter_field: str = ""
    se_file_table_document_field: str = ""

    se_classification_activity_id: str = ""
    se_action_sgs: str = ""
    se_action_bf: str = ""
    se_action_tp: str = ""
    se_action_exception: str = ""
    se_form_entity_id: str = ""
    se_log_attribute_id: str = ""

    def action_for(self, document_type: DocumentType) -> str:
        return {
            DocumentType.SGS: self.se_action_sgs,
            DocumentType.BF: self.se_action_bf,
            DocumentType.TP: self.se_action_tp,
        }[document_type]


def load_secret_into_env() -> None:
    secret_id = os.environ.get("SETTINGS_SECRET_ID")
    if not secret_id:
        return

    import boto3

    payload = boto3.client("secretsmanager").get_secret_value(SecretId=secret_id)["SecretString"]
    for key, value in json.loads(payload).items():
        os.environ.setdefault(key.upper(), value if isinstance(value, str) else json.dumps(value))


@cache
def get_settings() -> Settings:
    load_secret_into_env()
    return Settings()
