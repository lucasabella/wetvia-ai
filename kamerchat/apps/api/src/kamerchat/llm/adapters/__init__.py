"""LLM-adapters: de echte OpenAI-compatibele client en een fake voor tests."""

from kamerchat.llm.adapters.fake import FakeLlm, LlmCall, SoortOproep
from kamerchat.llm.adapters.openai_compat import LlmApiError, LlmHttpError, OpenAICompatibleLlm

__all__ = [
    "FakeLlm",
    "LlmApiError",
    "LlmCall",
    "LlmHttpError",
    "OpenAICompatibleLlm",
    "SoortOproep",
]
