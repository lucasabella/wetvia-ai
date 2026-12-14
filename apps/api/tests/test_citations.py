"""Pure citation-verifier regression tests."""

from __future__ import annotations

import ast
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest

from wetvia.citations import (
    CitationClaim,
    CitationSource,
    extract_article_references,
    extract_measurements,
    extract_quantities,
    retrieval_score_below_tau,
    verify_citations,
)


def _source(
    number: int = 1,
    *,
    text: str = "Synthetic source records 1,75 m.",
    start: date | str = date(2026, 1, 1),
    end: date | str | None = None,
    status: str = "geldend",
    article_status: str = "geldend",
    artikel: str = "",
    lid: str | None = None,
) -> CitationSource:
    return CitationSource(
        chunk_id=UUID(int=number),
        text=text,
        geldig_vanaf=start,
        geldig_tot=end,
        status=status,
        artikel_status=article_status,
        artikel=artikel,
        lid=lid,
    )


def test_extract_measurements_normalizes_decimal_and_unit_aliases() -> None:
    assert extract_measurements("1,75 m; 1.750 meter; 30 cm²; artikel 2.29") == frozenset(
        {
            (Decimal("1.75"), "m"),
            (Decimal("30"), "cm²"),
        }
    )


def test_extract_quantities_handles_dutch_counts_and_time_without_reading_ids() -> None:
    quantities = extract_quantities(
        "3 woningen, 18 jaar, 5 uur, 1 graad; artikel 2.29; ID 8 jaren."
    )

    assert quantities == frozenset(
        {
            (Decimal("3"), "woning"),
            (Decimal("18"), "jaar"),
            (Decimal("5"), "uur"),
            (Decimal("1"), "graad"),
        }
    )


def test_extract_quantities_reads_dutch_cardinal_words() -> None:
    quantities = extract_quantities(
        "korter dan vijf jaar: één maand; Twee maanden; zeven jaren; "
        "eenentwintig jaar; tweeëntwintig dagen; zeventien uur; honderd meter."
    )

    assert quantities == frozenset(
        {
            (Decimal("5"), "jaar"),
            (Decimal("1"), "maand"),
            (Decimal("2"), "maand"),
            (Decimal("7"), "jaar"),
            (Decimal("21"), "jaar"),
            (Decimal("22"), "dag"),
            (Decimal("17"), "uur"),
            (Decimal("100").normalize(), "m"),
        }
    )


def test_extract_quantities_ignores_article_een_and_non_count_words() -> None:
    assert extract_quantities("binnen een maand; de in acht te nemen termijn") == frozenset()


def test_extract_quantities_reads_ordinal_deadlines() -> None:
    quantities = extract_quantities(
        "niet later dan de vijfde dag na de adreswijziging; de achtste week; het eerste lid"
    )

    assert quantities == frozenset({(Decimal("5"), "dag"), (Decimal("8"), "week")})


def test_verifier_accepts_a_term_stated_as_an_ordinal_day() -> None:
    source = _source(text="Hij doet niet later dan de vijfde dag na de adreswijziging aangifte.")

    result = verify_citations(
        [
            CitationClaim("Geef de verhuizing binnen 5 dagen door.", (source.chunk_id,)),
            CitationClaim("Geef de verhuizing binnen 7 dagen door.", (source.chunk_id,)),
        ],
        {source.chunk_id: source},
        date(2026, 10, 31),
    )

    assert [claim.point_index for claim in result.verified_claims] == [0]
    assert result.removed_count == 1


def test_extract_quantities_reads_dutch_euro_amounts() -> None:
    quantities = extract_quantities(
        "per uur € 10,60per 1 juli 2026: € 14,99; maand € 2.337,00; 1.653,60 euro; €14.99; € 250"
    )

    assert quantities == frozenset(
        {
            (Decimal("10.6"), "€"),
            (Decimal("14.99"), "€"),
            (Decimal("2337"), "€"),
            (Decimal("1653.6"), "€"),
            (Decimal("250"), "€"),
        }
    )


@pytest.mark.parametrize(
    ("claim_text", "kept"),
    [
        ("Het minimumloon is € 14,99 per uur.", True),
        ("Per maand is dat € 2.337.", True),
        ("Het minimumloon is € 15,50 per uur.", False),
        ("Het minimumloon is 14 euro per uur.", False),
    ],
)
def test_verifier_checks_euro_amounts(claim_text: str, kept: bool) -> None:
    source = _source(text="per 1 juli 2026: € 14,99; per maand € 2.337,00")

    result = verify_citations(
        [CitationClaim(claim_text, (source.chunk_id,))],
        {source.chunk_id: source},
        date(2026, 10, 31),
    )

    assert (result.removed_count == 0) is kept


def test_verifier_matches_digits_in_claim_to_number_words_in_source() -> None:
    source = _source(
        text="korter dan vijf jaar heeft geduurd: één maand; "
        "vijf jaar of langer, maar korter dan tien jaar heeft geduurd: twee maanden."
    )

    result = verify_citations(
        [
            CitationClaim(
                "Na 5 jaar dienst geldt 2 maanden in plaats van 1 maand.", (source.chunk_id,)
            ),
            CitationClaim("Na tien jaar geldt drie maanden.", (source.chunk_id,)),
        ],
        {source.chunk_id: source},
        date(2026, 10, 31),
    )

    assert [claim.point_index for claim in result.verified_claims] == [0]
    assert result.removed_count == 1
    assert "unsupported measurements 3 maand" in result.notes[0]


@pytest.mark.parametrize(
    ("claim_text", "unsupported_pair"),
    [
        ("Synthetic claim allows 3 woningen.", "3 woning"),
        ("Synthetic claim lasts 18 jaar.", "18 jaar"),
        ("Synthetic claim lasts 5 uur.", "5 uur"),
        ("Synthetic claim has 1 graad.", "1 graad"),
    ],
)
def test_verifier_removes_unsupported_bare_count_and_time_quantities(
    claim_text: str,
    unsupported_pair: str,
) -> None:
    source = _source(text="Synthetic source records 2 woningen, 17 jaar, 4 uur, 0 graden.")

    result = verify_citations(
        [CitationClaim(claim_text, (source.chunk_id,))],
        {source.chunk_id: source},
        date(2026, 10, 31),
    )

    assert result.verified_claims == ()
    assert result.removed_count == 1
    assert any(unsupported_pair in note for note in result.notes)


def test_verifier_removes_point_with_mixed_known_and_unknown_source_ids() -> None:
    valid = _source()
    unknown = UUID(int=99)
    result = verify_citations(
        [CitationClaim("Synthetic point states 1.750 meter.", (unknown, valid.chunk_id))],
        {valid.chunk_id: valid},
        date(2026, 1, 1),
    )

    assert result.verified_claims == ()
    assert result.removed_count == 1
    assert any("unknown source ID removed" in note for note in result.notes)
    assert any("at least one source ID was unknown" in note for note in result.notes)


def test_verifier_removes_unsupported_number_measure_pair() -> None:
    source = _source(text="Synthetic source records 1.75 m.")
    result = verify_citations(
        [CitationClaim("Synthetic point records 1.50 m.", (source.chunk_id,))],
        {source.chunk_id: source},
        date(2026, 10, 31),
    )

    assert result.verified_claims == ()
    assert result.removed_count == 1
    assert "unsupported measurements 1.5 m" in result.notes[0]
    assert result.strict_majority_removed


@pytest.mark.parametrize(
    ("source", "expected_note"),
    [
        (_source(start="not-a-date"), "invalid source dates"),
        (_source(start=date(2026, 2, 1), end=date(2026, 1, 1)), "invalid source date range"),
        (_source(start=date(2026, 2, 1), end=date(2026, 12, 31)), "source invalid on peildatum"),
        (_source(status="vervallen"), "repealed source removed"),
        (_source(article_status="vervallen"), "repealed source removed"),
    ],
)
def test_invalid_dates_future_sources_and_repealed_articles_are_removed(
    source: CitationSource,
    expected_note: str,
) -> None:
    result = verify_citations(
        [CitationClaim("Synthetic claim.", (source.chunk_id,))],
        {source.chunk_id: source},
        date(2026, 1, 31),
    )

    assert result.verified_claims == ()
    assert result.removed_count == 1
    assert any(expected_note in note for note in result.notes)


def test_validity_boundaries_are_inclusive_and_invalid_peildatum_fails_closed() -> None:
    source = _source(start=date(2026, 1, 1), end=date(2026, 1, 31))
    sources = {source.chunk_id: source}
    claim = CitationClaim("Synthetic claim.", (source.chunk_id,))

    first_day = verify_citations([claim], sources, date(2026, 1, 1))
    last_day = verify_citations([claim], sources, date(2026, 1, 31))
    assert first_day.removed_count == 0
    assert last_day.removed_count == 0

    invalid = verify_citations([claim], sources, "2026-02-30")
    datetime_value = verify_citations([claim], sources, datetime(2026, 1, 31))
    assert invalid.verified_claims == datetime_value.verified_claims == ()
    assert invalid.removed_count == datetime_value.removed_count == 1
    assert "invalid peildatum" in invalid.notes[0]


def test_majority_rule_is_strict_not_inclusive() -> None:
    source = _source()
    sources = {source.chunk_id: source}
    supported = CitationClaim("Synthetic point states 1,75 m.", (source.chunk_id,))
    unsupported = CitationClaim("Synthetic point states 2,00 m.", (source.chunk_id,))

    half = verify_citations([supported, unsupported], sources, date(2026, 10, 31))
    majority = verify_citations([supported, unsupported, unsupported], sources, date(2026, 10, 31))
    assert half.removed_count == 1
    assert not half.strict_majority_removed
    assert majority.removed_count == 2
    assert majority.strict_majority_removed


def test_retrieval_threshold_uses_strict_comparison_and_fails_closed_on_nan() -> None:
    assert retrieval_score_below_tau(0.009, 0.01)
    assert not retrieval_score_below_tau(0.01, 0.01)
    assert retrieval_score_below_tau(float("nan"), 0.01)
    with pytest.raises(ValueError, match="tau"):
        retrieval_score_below_tau(0.1, -0.1)


def test_citations_module_has_no_answer_or_retrieval_imports() -> None:
    root = Path(__file__).resolve().parents[1] / "src" / "wetvia" / "citations"
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module is not None:
                assert not node.module.startswith(("wetvia.answer", "wetvia.retrieval"))
            if isinstance(node, ast.Import):
                assert all(
                    not alias.name.startswith(("wetvia.answer", "wetvia.retrieval"))
                    for alias in node.names
                )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Zie artikel 2.29.", frozenset({("2.29", None)})),
        ("Volgens artikel 4, tweede lid is dit vrij.", frozenset({("4", "2")})),
        ("Op grond van artikel 4 lid 3 geldt dit.", frozenset({("4", "3")})),
        ("Artikel 2:29 en artikel 2.29 zijn hetzelfde.", frozenset({("2.29", None)})),
        ("Er staat niets over artikelen hier.", frozenset()),
    ],
)
def test_extract_article_references(text: str, expected: frozenset[tuple[str, str | None]]) -> None:
    assert extract_article_references(text) == expected


def test_verify_removes_claim_with_invented_article_reference() -> None:
    source = _source(1, text="Een dakkapel is vergunningvrij.", artikel="2.29")
    result = verify_citations(
        [CitationClaim("Volgens artikel 9.99 is alles vergunningvrij.", (source.chunk_id,))],
        {source.chunk_id: source},
        date(2026, 1, 1),
    )
    assert result.verified_claims == ()
    assert result.removed_count == 1
    assert any("unsupported article references artikel 9.99" in note for note in result.notes)


def test_verify_keeps_claim_backed_by_matching_article_and_lid() -> None:
    source = _source(1, text="Een dakkapel is vergunningvrij.", artikel="2.29", lid="2")
    result = verify_citations(
        [CitationClaim("Artikel 2.29, tweede lid noemt de dakkapel.", (source.chunk_id,))],
        {source.chunk_id: source},
        date(2026, 1, 1),
    )
    assert [claim.point_index for claim in result.verified_claims] == [0]
    assert result.removed_count == 0


def test_verify_removes_claim_when_lid_does_not_match() -> None:
    source = _source(1, text="Een dakkapel is vergunningvrij.", artikel="2.29", lid="2")
    result = verify_citations(
        [CitationClaim("Artikel 2.29 lid 5 noemt de dakkapel.", (source.chunk_id,))],
        {source.chunk_id: source},
        date(2026, 1, 1),
    )
    assert result.verified_claims == ()
    assert any("artikel 2.29 lid 5" in note for note in result.notes)


@pytest.mark.parametrize(
    ("claim_text", "kept"),
    [
        ("Men verzekert zich tegen het risico van artikel 10.", True),
        ("Uitgezonderd is de militair uit artikel 1, eerste lid.", True),
        ("Uitgezonderd is de militair uit artikel 1.", True),
        ("Uitgezonderd is de militair uit artikel 1 lid 2.", False),
        ("Artikel 64 regelt de uitzondering.", False),
    ],
)
def test_verify_accepts_article_reference_quoted_from_source_text(
    claim_text: str,
    kept: bool,
) -> None:
    source = _source(
        1,
        text="Verplicht is te verzekeren tegen het in artikel 10 bedoelde risico, "
        "behalve de militair als bedoeld in artikel 1, eerste lid.",
        artikel="2",
    )
    result = verify_citations(
        [CitationClaim(claim_text, (source.chunk_id,))],
        {source.chunk_id: source},
        date(2026, 1, 1),
    )
    assert (result.removed_count == 0) is kept


def test_verify_removes_article_reference_when_source_has_no_article_label() -> None:
    source = _source(1, text="Een dakkapel is vergunningvrij.")
    result = verify_citations(
        [CitationClaim("Artikel 2.29 noemt de dakkapel.", (source.chunk_id,))],
        {source.chunk_id: source},
        date(2026, 1, 1),
    )
    assert result.removed_count == 1


@pytest.mark.parametrize(
    "invented",
    [
        "Deze tekst noemt 5 meter.",
        "Zie art. 18.7 voor deze tekst.",
        "Zie BWBR1234567 voor deze tekst.",
        "De datum is 1 januari 2030.",
        "Raadpleeg https://example.invalid voor de tekst.",
        "Dit is een melding.",
    ],
)
def test_quote_scope_rejects_unverified_details_and_direct_negation(invented):
    quote = "Dit is geen melding."
    source = _source(text=quote + " Een ander voorbeeld noemt 5 meter.")
    claim = CitationClaim(invented, (source.chunk_id,), (quote,))
    result = verify_citations([claim], {source.chunk_id: source}, date(2026, 1, 1))
    assert result.removed_count == 1 and not result.verified_claims


@pytest.mark.parametrize(
    "quote", ["5 meter is de grens", "15 meter is de gren", "15 meter is de grens. Extra"]
)
def test_fragments_cannot_change_a_number_or_cut_a_word(quote):
    source = _source(text="15 meter is de grens.")
    claim = CitationClaim(quote, (source.chunk_id,), (quote,))
    assert verify_citations([claim], {source.chunk_id: source}, date(2026, 1, 1)).removed_count == 1


def test_each_quote_must_be_in_its_own_source():
    first = _source(text="Eerste synthetische bron.")
    other = _source(2, text="Tweede synthetische bron.")
    sources = {s.chunk_id: s for s in (first, other)}
    ids = tuple(sources)
    for quotes, expected in [
        ((first.text, other.text), 0),
        ((other.text, first.text), 1),
        ((first.text,), 1),
    ]:
        result = verify_citations(
            [CitationClaim(first.text, ids, quotes)], sources, date(2026, 1, 1)
        )
        assert result.removed_count == expected


@pytest.mark.parametrize(
    ("claim", "accepted"),
    [
        ("Artikel 4.5 lid 1 noemt maximaal 3 meter.", True),
        ("Artikel 4.5 lid 9 noemt maximaal 3 meter.", False),
        ("Artikel 4.5 van de Awb noemt maximaal 3 meter.", False),
        ("Artikel 4.5 noemt minimaal 3 meter.", False),
    ],
)
def test_strict_scope_member_law_and_bound(claim, accepted):
    source = _source(text="1. Synthetische test met maximaal 3 meter.", artikel="4.5")
    result = verify_citations(
        [CitationClaim(claim, (source.chunk_id,), (source.text,))],
        {source.chunk_id: source},
        date(2026, 1, 1),
    )
    assert bool(result.verified_claims) is accepted


def test_strict_unrelated_claim_cannot_borrow_a_valid_quote():
    source = _source(text="Toetsfragment over ventilatie van garages.")
    claim = CitationClaim(
        "Een hypotheek wordt altijd goedgekeurd.", (source.chunk_id,), (source.text,)
    )
    result = verify_citations([claim], {source.chunk_id: source}, date(2026, 1, 1))
    assert result.removed_count == 1


@pytest.mark.parametrize(
    ("text", "quote", "claim"),
    [
        (
            "Het is niet verplicht om te tekenen.",
            "verplicht om te tekenen.",
            "Verplicht om te tekenen.",
        ),
        ("Het is toegestaan, tenzij er bezwaar is.", "Het is toegestaan", "Het is toegestaan."),
        (
            "De test is niet verplicht.",
            "De test is niet verplicht.",
            "Volgens ons is de test verplicht.",
        ),
        (
            "De termijn is ten hoogste drie weken.",
            "De termijn is ten hoogste drie weken.",
            "De termijn is minimaal 3 weken.",
        ),
        (
            "De aanvraag kan zes weken duren.",
            "De aanvraag kan zes weken duren.",
            "De hypotheek kan zes weken duren.",
        ),
        (
            "De aanvraag kan zes weken duren.",
            "De aanvraag kan zes weken duren.",
            "De aanvraag kan zes weken duren. De hypotheek is gegarandeerd.",
        ),
        ("Het tarief is 5 procent.", "Het tarief is 5 procent.", "Het tarief is 10%."),
        (
            "De termijn is vijf werkdagen.",
            "De termijn is vijf werkdagen.",
            "De termijn is vijf kalenderdagen.",
        ),
    ],
)
def test_strict_scope_preserves_qualifiers_and_does_not_transfer_numbers(text, quote, claim):
    source = _source(text=text)
    result = verify_citations(
        [CitationClaim(claim, (source.chunk_id,), (quote,))],
        {source.chunk_id: source},
        date(2026, 12, 13),
    )
    assert result.removed_count == 1


def test_supported_temporal_count_and_percent_forms_normalize():
    assert extract_quantities("5 procent") == extract_quantities("5%") == {(Decimal("5"), "%")}
    assert extract_quantities("zes werkdagen") == extract_quantities("6 werkdagen")
    assert extract_quantities("5 kalenderdagen") != extract_quantities("5 werkdagen")
