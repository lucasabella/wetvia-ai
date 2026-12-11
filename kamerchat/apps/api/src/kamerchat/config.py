"""Settings. Alleen ``bootstrap`` en de CLI lezen dit; modules krijgen waarden geinjecteerd."""

from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Alle runtime-instellingen, uit de omgeving of ``.env``."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    database_url: str = Field(description="postgresql+psycopg://... van de applicatiedatabase")

    tk_base_url: str = "https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0"
    tk_page_size: int = 250
    tk_timeout_seconds: float = 60.0

    llm_base_url: str = "https://api.scaleway.ai/v1"
    llm_model: str = ""
    llm_api_key: str = ""
    llm_timeout_seconds: float = 60.0

    embedding_provider: Literal["local", "http", "fake"] = "local"
    embedding_model: str = "intfloat/multilingual-e5-large-instruct"
    embedding_dimension: int = 1024
    embedding_batch_size: int = 32
    embedding_base_url: str = ""
    embedding_api_key: str = ""

    retrieval_candidates: int = 50
    retrieval_k: int = 8
    answer_abstention_tau: float = 0.62
    answer_max_sources: int = 8
    answer_max_source_tokens: int = 8000
    answer_max_tokens: int = 1200
    answer_temperature: float = 0.2

    log_level: str = "INFO"


__all__ = ["Settings"]
