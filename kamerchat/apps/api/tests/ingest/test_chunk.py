"""Tests voor de chunking: grenzen, overlap, samenvoegen en attributie."""

from __future__ import annotations

import itertools
from datetime import date, datetime
from pathlib import Path
from uuid import UUID

import pytest

from kamerchat.ingest.chunk import ChunkDraft, chunk_verslag
from kamerchat.ingest.parse import ParsedVerslag, SpeechUnit, UnitSoort, parse_verslag

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
GROOT = FIXTURES / "verslag_plenair_2023-12-19.xml"
KLEIN = FIXTURES / "verslag_commissie_2024-01-30.xml"

BOSMA_ID = UUID("8d044503-5b3b-45bc-9067-ffdfcf626464")
MULDER_ID = UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
LANGE_BIJDRAGE = " ".join(["Dit is een lange bijdrage over de zorg en de begroting."] * 10)
KORTE_BIJDRAGE = "Dank u wel, voorzitter."


def maak_unit(
    tekst: str,
    *,
    soort: UnitSoort = "spreker",
    spreker_id: UUID | None = BOSMA_ID,
    spreker_naam: str | None = "Bosma",
    spreker_fractie: str | None = "PVV",
    agendapunt_titel: str | None = "Debat over de zorg",
    tijd_begin: datetime | None = datetime(2023, 12, 19, 14, 0),
) -> SpeechUnit:
    """Bouw één unit zonder XML, voor de chunking-tests."""
    return SpeechUnit(
        soort=soort,
        tekst=tekst,
        spreker_id=spreker_id,
        spreker_naam=spreker_naam,
        spreker_fractie=spreker_fractie,
        spreker_functie="lid Tweede Kamer",
        is_voorzitter=False,
        activiteit_soort="Plenair debat",
        agendapunt_titel=agendapunt_titel,
        agendapunt_onderwerp="de zorg",
        parlisid="2023Z12345",
        tijd_begin=tijd_begin,
        tijd_eind=None,
    )


def maak_verslag(*units: SpeechUnit) -> ParsedVerslag:
    """Bouw een minimaal geparseerd verslag om te chunken."""
    return ParsedVerslag(
        titel="26e vergadering, dinsdag 19 december 2023",
        datum=date(2023, 12, 19),
        vergaderjaar="2023-2024",
        zaal="Plenaire zaal",
        soort="Plenair",
        units=units,
    )


def test_verslag_zonder_units_geeft_een_lege_tuple() -> None:
    assert chunk_verslag(maak_verslag()) == ()
    assert chunk_verslag(maak_verslag(maak_unit("   \n\t  "))) == ()


def test_indexen_zijn_sequentieel_en_beginnen_bij_nul() -> None:
    units = tuple(
        maak_unit(
            f"Bijdrage nummer {nummer} over de zorg.",
            spreker_id=UUID(int=nummer),
            spreker_naam=f"Spreker {nummer}",
        )
        for nummer in range(1, 6)
    )
    chunks = chunk_verslag(maak_verslag(*units), max_woorden=5, overlap=1, min_woorden=0)
    assert len(chunks) > len(units)
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))


def test_lange_spreekbeurt_splitst_op_zinsgrenzen_met_overlap() -> None:
    zinnen = [
        f"Zin nummer {nummer} gaat over de zorg en over de begroting van het kabinet."
        for nummer in range(60)
    ]
    unit = maak_unit(" ".join(zinnen))

    chunks = chunk_verslag(maak_verslag(unit), max_woorden=100, overlap=20)

    assert len(chunks) > 1
    assert all(len(chunk.tekst.split()) <= 120 for chunk in chunks)
    # Nooit midden in een zin: elk stuk eindigt op een zinseinde.
    assert all(chunk.tekst.endswith(".") for chunk in chunks)
    assert all(chunk.spreker_naam == "Bosma" for chunk in chunks)
    assert all(chunk.spreker_id == BOSMA_ID for chunk in chunks)
    # Elk vervolgstuk begint met de laatste overlap-woorden van het stuk ervoor.
    for vorige, volgende in itertools.pairwise(chunks):
        assert volgende.tekst.split()[:20] == vorige.tekst.split()[-20:]


def test_overlap_nul_geeft_geen_herhaalde_woorden() -> None:
    zinnen = [f"Zin {nummer} over de zorg en de begroting." for nummer in range(40)]
    unit = maak_unit(" ".join(zinnen))

    chunks = chunk_verslag(maak_verslag(unit), max_woorden=50, overlap=0)

    assert len(chunks) > 1
    for vorige, volgende in itertools.pairwise(chunks):
        assert volgende.tekst.split()[0] != vorige.tekst.split()[-1]


def test_enkele_te_lange_zin_wordt_nooit_midden_in_een_woord_geknipt() -> None:
    woorden = [f"woord{nummer}" for nummer in range(500)]
    unit = maak_unit(" ".join(woorden) + ".")

    chunks = chunk_verslag(maak_verslag(unit), max_woorden=100, overlap=10)

    assert len(chunks) > 1
    assert all(len(chunk.tekst.split()) <= 110 for chunk in chunks)
    toegestaan = set(woorden) | {"woord499."}
    for chunk in chunks:
        assert all(woord in toegestaan for woord in chunk.tekst.split())


def test_korte_unit_plakt_aan_de_volgende_van_dezelfde_spreker() -> None:
    units = maak_verslag(
        maak_unit(LANGE_BIJDRAGE),
        maak_unit(KORTE_BIJDRAGE),
        maak_unit(LANGE_BIJDRAGE),
    )

    chunks = chunk_verslag(units, max_woorden=350, overlap=0, min_woorden=25)

    assert len(chunks) == 2
    assert chunks[1].tekst.startswith(KORTE_BIJDRAGE)
    assert chunks[1].spreker_naam == "Bosma"


def test_korte_unit_plakt_aan_de_vorige_als_er_geen_volgende_is() -> None:
    units = maak_verslag(maak_unit(LANGE_BIJDRAGE), maak_unit(KORTE_BIJDRAGE))

    chunks = chunk_verslag(units, max_woorden=350, overlap=0, min_woorden=25)

    assert len(chunks) == 1
    assert chunks[0].tekst.endswith(KORTE_BIJDRAGE)


def test_korte_unit_zonder_buur_van_dezelfde_spreker_vervalt() -> None:
    units = maak_verslag(
        maak_unit("KORTE MARKER VAN BOSMA.", spreker_naam="Bosma"),
        maak_unit(
            LANGE_BIJDRAGE, spreker_id=MULDER_ID, spreker_naam="Mulder", spreker_fractie="VVD"
        ),
    )

    chunks = chunk_verslag(units, max_woorden=350, overlap=0, min_woorden=25)

    assert len(chunks) == 1
    assert chunks[0].spreker_naam == "Mulder"
    assert "KORTE MARKER VAN BOSMA." not in chunks[0].tekst


def test_min_woorden_nul_laat_korte_units_staan() -> None:
    units = maak_verslag(maak_unit(KORTE_BIJDRAGE))

    chunks = chunk_verslag(units, min_woorden=0)

    assert len(chunks) == 1
    assert chunks[0].tekst == KORTE_BIJDRAGE


def test_nooit_twee_sprekers_in_een_chunk() -> None:
    units: list[SpeechUnit] = []
    for _ in range(6):
        units.append(maak_unit(" ".join(["ALFA"] * 30), spreker_id=BOSMA_ID, spreker_naam="Bosma"))
        units.append(
            maak_unit(
                " ".join(["BETA"] * 30),
                spreker_id=MULDER_ID,
                spreker_naam="Mulder",
                spreker_fractie="VVD",
            )
        )
    units.append(maak_unit("ALFA kort", spreker_id=BOSMA_ID, spreker_naam="Bosma"))
    units.append(maak_unit("BETA kort", spreker_id=MULDER_ID, spreker_naam="Mulder"))

    chunks = chunk_verslag(maak_verslag(*units), max_woorden=80, overlap=10, min_woorden=10)

    assert chunks
    for chunk in chunks:
        heeft_alfa = "ALFA" in chunk.tekst
        heeft_beta = "BETA" in chunk.tekst
        assert heeft_alfa != heeft_beta
        assert chunk.spreker_naam == ("Bosma" if heeft_alfa else "Mulder")


def test_agendapunt_inleiding_wordt_aparte_chunk_zonder_spreker() -> None:
    inleiding = maak_unit(
        "Aan de orde is de behandeling van het wetsvoorstel Zorg en Zekerheid (36470, nr. 2).",
        soort="agendapunt_inleiding",
        spreker_id=None,
        spreker_naam=None,
        spreker_fractie=None,
        agendapunt_titel="Debat over de zorg",
    )
    chunks = chunk_verslag(maak_verslag(inleiding), min_woorden=0)

    assert len(chunks) == 1
    assert chunks[0].soort == "agendapunt_inleiding"
    assert chunks[0].spreker_naam is None
    assert chunks[0].spreker_id is None


def test_validatie_van_de_grenzen() -> None:
    verslag = maak_verslag(maak_unit(LANGE_BIJDRAGE))
    with pytest.raises(ValueError, match="max_woorden"):
        chunk_verslag(verslag, max_woorden=0)
    with pytest.raises(ValueError, match="overlap"):
        chunk_verslag(verslag, max_woorden=100, overlap=100)
    with pytest.raises(ValueError, match="min_woorden"):
        chunk_verslag(verslag, min_woorden=-1)


@pytest.mark.parametrize("pad", [GROOT, KLEIN], ids=["plenair", "commissie"])
def test_echte_verslagen_blijven_binnen_de_grenzen(pad: Path) -> None:
    parsed = parse_verslag(pad.read_bytes())

    chunks = chunk_verslag(parsed)

    assert len(chunks) > len(parsed.units) / 2
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert all(chunk.tekst.strip() for chunk in chunks)
    assert all(len(chunk.tekst.split()) <= 350 + 60 for chunk in chunks)
    assert {chunk.soort for chunk in chunks} <= {"spreker", "agendapunt_inleiding"}
    assert all(chunk.spreker_naam is not None for chunk in chunks if chunk.soort == "spreker")


def test_interruptietekst_blijft_in_de_chunk_van_de_spreker() -> None:
    parsed = parse_verslag(GROOT.read_bytes())

    chunks: tuple[ChunkDraft, ...] = chunk_verslag(parsed)

    met_interruptie = [chunk for chunk in chunks if "[interruptie:" in chunk.tekst]
    assert len(met_interruptie) > 5
    assert all(chunk.spreker_naam is not None for chunk in met_interruptie)
    helder = [
        chunk
        for chunk in met_interruptie
        if chunk.spreker_naam == "Helder" and "[interruptie: Bosma (PVV)]" in chunk.tekst
    ]
    assert helder
    assert all(chunk.spreker_fractie == "BBB" for chunk in helder)
