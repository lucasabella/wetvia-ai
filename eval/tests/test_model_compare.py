"""Tests for the multi-model comparison harness; no network and no model.

The interesting part is the reasoning payload: GLM and DeepSeek return ``content``
as a list of typed parts, where the answer sits in a ``text`` part next to a
``thinking`` part. These tests pin that parsing and the price arithmetic.
"""

from __future__ import annotations

from typing import cast

import httpx
import pytest

from wetvia_eval.model_compare import (
    CHINESE_MODELS,
    REFERENCE_MODELS,
    CloudModel,
    ContentPartsProvider,
    _text_from_content,
)


def test_text_from_plain_string() -> None:
    assert _text_from_content('{"status":"beantwoord"}') == '{"status":"beantwoord"}'


def test_text_from_reasoning_parts_skips_thinking() -> None:
    content = [
        {"type": "thinking", "thinking": [{"type": "text", "text": "eerst nadenken"}]},
        {"type": "text", "text": '{"status":'},
        {"type": "text", "text": '"beantwoord"}'},
    ]
    assert _text_from_content(content) == '{"status":"beantwoord"}'


def test_text_from_thinking_only_is_empty() -> None:
    content = [{"type": "thinking", "thinking": [{"type": "text", "text": "nog aan het denken"}]}]
    assert _text_from_content(content) == ""


def test_text_from_unexpected_shapes_is_empty() -> None:
    assert _text_from_content(None) == ""
    assert _text_from_content({"type": "text"}) == ""
    assert _text_from_content([{"type": "text", "text": 3}]) == ""


def test_cost_uses_measured_tokens() -> None:
    model = CloudModel("m", "label", 1.4, 4.4)
    provider = ContentPartsProvider(
        base_url="https://example.invalid/v1",
        model=model.model_id,
        api_key="test",
        client=cast(httpx.AsyncClient, None),
    )
    provider.prompt_tokens = 1_000_000
    provider.completion_tokens = 1_000_000
    assert provider.cost_usd(model) == pytest.approx(5.8)


def test_cost_is_absent_without_a_published_price() -> None:
    model = CloudModel("m", "label", 0.0, 0.0)
    provider = ContentPartsProvider(
        base_url="https://example.invalid/v1",
        model=model.model_id,
        api_key="test",
        client=cast(httpx.AsyncClient, None),
    )
    assert provider.cost_usd(model) is None


def test_chinese_models_all_have_a_price_or_a_note() -> None:
    for model in CHINESE_MODELS:
        priced = model.input_usd_per_million > 0 and model.output_usd_per_million > 0
        assert priced or model.note, model.model_id


def test_reference_models_are_the_known_baselines() -> None:
    ids = {model.model_id for model in REFERENCE_MODELS}
    assert ids == {"ministral-3b-latest", "mistral-medium-latest"}
