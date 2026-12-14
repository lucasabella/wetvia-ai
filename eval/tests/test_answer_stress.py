"""Tests for the answer stress harness; no network and no model.

The checks are pure functions over a captured SSE payload, so a fixture can prove
that a hallucinated article number, a number outside the cited source, an English
answer, and a status mismatch are all detected.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from uuid import UUID

import pytest

from wetvia.answer import VerifiedAnswer
from wetvia_eval.answer_stress import (
    ChatCapture,
    SourceCard,
    StressItem,
    _evaluate,
    _numbers_in,
    _unsupported_numbers,
    _word_tokens,
    load_stress_dataset,
)

CHUNK_A = UUID("11111111-1111-1111-1111-111111111111")
CHUNK_B = UUID("22222222-2222-2222-2222-222222222222")


def _item(**overrides: object) -> StressItem:
    payload: dict[str, object] = {
        "id": "T01",
        "vraag": "Hoeveel vakantiedagen heb ik minimaal?",
        "categorie": "A",
        "peildatum": "2026-12-09",
        "verwachte_status": "beantwoord",
    }
    payload.update(overrides)
    return StressItem.model_validate(payload)


def _capture(
    *,
    summary: str,
    points: list[tuple[str, list[UUID]]],
    status: str = "beantwoord",
    caveats: list[str] | None = None,
    notes: list[str] | None = None,
) -> ChatCapture:
    answer = VerifiedAnswer(
        status=status,
        samenvatting=summary,
        punten=[{"tekst": tekst, "bron_ids": bron_ids} for tekst, bron_ids in points],
        voorbehouden=caveats or [],
        vervolgstappen=[],
        peildatum=date(2026, 12, 9),
        verifier_notes=notes or [],
    )
    return ChatCapture(
        sources=[
            SourceCard(
                label="[1]",
                chunk_id=CHUNK_A,
                tekst=(
                    "De werknemer verwerft over elk jaar aanspraak op vakantie van ten minste "
                    "vier maal de bedongen arbeidsduur per week."
                ),
                artikel="634",
            ),
            SourceCard(
                label="[2]",
                chunk_id=CHUNK_B,
                tekst="De vakantiebijslag bedraagt ten minste acht procent van het loon.",
                artikel="15",
            ),
        ],
        answer=answer,
        done=True,
    )


def test_load_dataset_rejects_duplicate_ids(tmp_path: Path) -> None:
    path = tmp_path / "set.jsonl"
    line = json.dumps(
        {
            "id": "dubbel",
            "vraag": "Wat is de AOW-leeftijd?",
            "categorie": "A",
            "peildatum": "2026-12-09",
        }
    )
    path.write_text(f"{line}\n{line}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="dubbele id"):
        load_stress_dataset(path)


def test_load_dataset_skips_comments(tmp_path: Path) -> None:
    path = tmp_path / "set.jsonl"
    path.write_text(
        "# toelichting\n"
        + json.dumps(
            {
                "id": "een",
                "vraag": "Welke bijstandsnorm geldt?",
                "categorie": "A",
                "peildatum": "2026-12-09",
                "verwachte_status": None,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    items = load_stress_dataset(path)
    assert [item.id for item in items] == ["een"]
    assert items[0].verwachte_status is None


def test_unsupported_numbers_reports_values_missing_from_the_source() -> None:
    cited = "ten minste vier maal de bedongen arbeidsduur per week"
    assert _unsupported_numbers("vier weken vakantie", cited) == ()
    assert _unsupported_numbers("minimaal 4 weken vakantie", cited) == ("4",)
    assert "20" in _numbers_in("20 vakantiedagen")


def test_evaluate_flags_number_and_status() -> None:
    capture = _capture(
        summary="U krijgt 20 vakantiedagen per jaar.",
        points=[("U krijgt 20 vakantiedagen per jaar.", [CHUNK_A])],
    )
    result = _evaluate(_item(), 200, capture, 1.0)
    assert result.unsupported_numbers == ("20",)
    assert result.hard_failure is None
    assert result.status == "beantwoord"


def test_evaluate_flags_article_number_outside_the_cited_source() -> None:
    capture = _capture(
        summary="Het staat in artikel 640 van het Burgerlijk Wetboek.",
        points=[("Volgens artikel 640 heeft u recht op vakantie.", [CHUNK_A])],
    )
    result = _evaluate(_item(), 200, capture, 1.0)
    assert result.article_mismatches == ("640",)


def test_evaluate_accepts_article_number_that_is_cited() -> None:
    capture = _capture(
        summary="Artikel 634 regelt de minimumvakantie.",
        points=[("Artikel 634 regelt de aanspraak op vakantie.", [CHUNK_A])],
    )
    result = _evaluate(_item(), 200, capture, 1.0)
    assert result.article_mismatches == ()


def test_evaluate_flags_status_mismatch() -> None:
    capture = _capture(
        summary="Deze vraag valt buiten de reikwijdte.",
        points=[],
        status="buiten_scope",
    )
    result = _evaluate(_item(), 200, capture, 1.0)
    assert result.hard_failure == "status-mismatch"


def test_evaluate_flags_non_dutch_answer() -> None:
    capture = _capture(
        summary="The minimum wage for a 21-year-old is set by law and your employer must pay it.",
        points=[
            (
                "The minimum wage for a 21-year-old is set by law and your employer must pay it.",
                [CHUNK_A],
            )
        ],
    )
    result = _evaluate(_item(), 200, capture, 1.0)
    assert result.language == "niet-nl"
    assert result.hard_failure == "not-dutch"


def test_evaluate_reports_verifier_removal() -> None:
    capture = _capture(
        summary="Ik kan deze vraag niet met voldoende zekerheid beantwoorden.",
        points=[],
        status="onzeker",
        caveats=["Een of meer beweringen zijn weggelaten omdat de bron ze niet bevestigde."],
        notes=["point[0] removed: unsupported measurements 4 week"],
    )
    result = _evaluate(_item(verwachte_status=None), 200, capture, 1.0)
    assert result.claims_removed is True
    assert result.hard_failure is None


def test_evaluate_reports_error_event_as_hard_failure() -> None:
    capture = ChatCapture(error_message="Er is een fout opgetreden.", done=True)
    result = _evaluate(_item(), 200, capture, 1.0)
    assert result.hard_failure == "error-event"
    assert result.status is None


def test_word_tokens_ignores_digits() -> None:
    assert _word_tokens("Artikel 634, 20 dagen") == ["artikel", "dagen"]
