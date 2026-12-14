"""Shared types. No I/O and no settings."""

from typing import Literal

from wetvia.core.references import Provision, named_provision, provision_aliases, provision_label
from wetvia.core.services import PublicService, public_service_url

LlmProvider = Literal["ollama", "openai_compat"]

__all__ = [
    "LlmProvider",
    "Provision",
    "PublicService",
    "named_provision",
    "provision_aliases",
    "provision_label",
    "public_service_url",
]
