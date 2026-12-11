"""De verifier is streng: een citaat dat niet letterlijk in de bron staat, bestaat niet."""

from __future__ import annotations

from collections.abc import Callable
from uuid import uuid4

from kamerchat.answer.schema import AnswerPoint, Citation
from kamerchat.citations.verifier import (
    normalizeer,
    quote_staat_in_bron,
    verifieer_citaten,
    verwijder_punten_zonder_bron,
)
from kamerchat.retrieval.ports import ScoredChunk


def test_normalizeer_haalt_opmaak_en_accenten_weg() -> None:
    """Quotes, streepjes, witruimte en diakritische tekens mogen niet uitmaken."""
    assert normalizeer("  'Spreidingswet'  —  “asiel”  ") == "spreidingswet asiel"
    assert normalizeer("Curaçaö") == "curacao"
    assert normalizeer("kabinet-Rutte") == "kabinet rutte"
    assert normalizeer("Asiel\u00a0zoekers\n\topvang") == "asiel zoekers opvang"


def test_quote_staat_in_bron_negeert_opmaak(brontekst: str) -> None:
    """Dezelfde woorden in een andere opmaak zijn nog steeds hetzelfde citaat."""
    assert quote_staat_in_bron("de spreidingswet is een slecht wetsvoorstel", brontekst)
    assert quote_staat_in_bron('De  spreidingswet is een "slecht" wetsvoorstel', brontekst)


def test_quote_van_minder_dan_drie_woorden_telt_niet(brontekst: str) -> None:
    """Kort is niet controleerbaar, dus geen citaat."""
    assert quote_staat_in_bron("spreidingswet", brontekst) is False
    assert quote_staat_in_bron("slecht wetsvoorstel", brontekst) is False


def test_parafrase_staat_niet_in_de_bron(brontekst: str) -> None:
    """Hetzelfde idee in andere woorden is geen letterlijk citaat."""
    assert quote_staat_in_bron("de spreidingswet deugt niet", brontekst) is False


def test_verifieer_citaten_houdt_letterlijk_citaat(
    maak_chunk: Callable[..., ScoredChunk], brontekst: str
) -> None:
    """Een citaat dat letterlijk in de bron staat, blijft staan zonder notitie."""
    chunk = maak_chunk(brontekst)
    citaat = Citation(
        bron_id=chunk.source.chunk_id,
        quote="de spreidingswet is een slecht wetsvoorstel",
    )

    gecontroleerd, notes = verifieer_citaten([citaat], {chunk.source.chunk_id: chunk.source})

    assert gecontroleerd == [citaat]
    assert notes == []


def test_verifieer_citaten_verwijdert_verzonnen_citaat(
    maak_chunk: Callable[..., ScoredChunk], brontekst: str
) -> None:
    """Een citaat dat de bron niet bevat, verdwijnt met een Nederlandse notitie."""
    chunk = maak_chunk(brontekst)
    citaat = Citation(
        bron_id=chunk.source.chunk_id,
        quote="de spreidingswet is een ramp voor het hele land",
    )

    gecontroleerd, notes = verifieer_citaten([citaat], {chunk.source.chunk_id: chunk.source})

    assert gecontroleerd == []
    assert len(notes) == 1
    assert "niet letterlijk" in notes[0]
    assert "Timmermans" in notes[0]


def test_verifieer_citaten_verwijdert_onbekende_bron(
    maak_chunk: Callable[..., ScoredChunk], brontekst: str
) -> None:
    """Een bron_id dat niet is meegestuurd, is per definitie onwaar."""
    chunk = maak_chunk(brontekst)
    citaat = Citation(
        bron_id=uuid4(),
        quote="de spreidingswet is een slecht wetsvoorstel",
    )

    gecontroleerd, notes = verifieer_citaten([citaat], {chunk.source.chunk_id: chunk.source})

    assert gecontroleerd == []
    assert len(notes) == 1
    assert "hoort niet bij de meegestuurde bronnen" in notes[0]


def test_verifieer_citaten_verwijdert_te_kort_citaat(
    maak_chunk: Callable[..., ScoredChunk], brontekst: str
) -> None:
    """Ook een bestaand woord van één lettergreep is geen verifieerbaar citaat."""
    chunk = maak_chunk(brontekst)
    citaat = Citation(bron_id=chunk.source.chunk_id, quote="spreidingswet")

    gecontroleerd, notes = verifieer_citaten([citaat], {chunk.source.chunk_id: chunk.source})

    assert gecontroleerd == []
    assert len(notes) == 1
    assert "niet controleerbaar" in notes[0]


def test_verwijder_punten_zonder_bron_laat_geldig_punt_staan() -> None:
    """Een punt dat volledig door een geldige bron wordt gedekt, blijft ongewijzigd."""
    bron_id = uuid4()
    punt = AnswerPoint(tekst="Timmermans noemde de wet slecht.", bron_ids=[bron_id])

    behouden, notes = verwijder_punten_zonder_bron([punt], {bron_id})

    assert behouden == [punt]
    assert notes == []


def test_verwijder_punten_zonder_bron_filtert_ongeldige_ids() -> None:
    """Een punt met één geldige en één ongeldige verwijzing blijft, maar wordt ingekort."""
    geldig, ongeldig = uuid4(), uuid4()
    punt = AnswerPoint(tekst="Timmermans noemde de wet slecht.", bron_ids=[geldig, ongeldig])

    behouden, notes = verwijder_punten_zonder_bron([punt], {geldig})

    assert len(behouden) == 1
    assert behouden[0].bron_ids == [geldig]
    assert len(notes) == 1
    assert "ingekort" in notes[0]


def test_verwijder_punten_zonder_bron_gooit_punt_weg() -> None:
    """Zonder één geldige verwijzing is het punt een bewering zonder bron."""
    punt = AnswerPoint(tekst="Timmermans noemde de wet slecht.", bron_ids=[uuid4()])

    behouden, notes = verwijder_punten_zonder_bron([punt], set())

    assert behouden == []
    assert len(notes) == 1
    assert "verwijderd" in notes[0]
