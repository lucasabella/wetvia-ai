"""Tests voor de XML-parser: echte verslagen plus één handgemaakte mini-XML."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from uuid import UUID

import pytest

from kamerchat.ingest.parse import NS, ParsedVerslag, parse_verslag

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
GROOT = FIXTURES / "verslag_plenair_2023-12-19.xml"
KLEIN = FIXTURES / "verslag_commissie_2024-01-30.xml"

BECKERMAN_ID = UUID("0da16b5e-9af5-44df-91cd-30788cac19dd")

MINI_XML = f"""<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<vlosCoreDocument xmlns="{NS}" soort="Eindpublicatie" status="Gecorrigeerd" versie="1.3">
  <vergadering soort="Plenair" objectid="11111111-1111-1111-1111-111111111111">
    <titel>Mini vergadering</titel>
    <zaal>Plenaire zaal</zaal>
    <vergaderjaar>2024-2025</vergaderjaar>
    <datum>2025-03-04T00:00:00</datum>
    <aanvangstijd>2025-03-04T14:00:00</aanvangstijd>
    <activiteit soort="Plenair debat" objectid="22222222-2222-2222-2222-222222222222">
      <titel>Debat over de zorg</titel>
      <onderwerp>de zorg</onderwerp>
      <parlisid>2025A01234</parlisid>
      <aanvangstijd>2025-03-04T14:05:00</aanvangstijd>
      <eindtijd>2025-03-04T14:30:00</eindtijd>
      <tekst>
        <alinea>
          <alineaitem>Debat over de <nadruk type="Vet">zorg</nadruk></alineaitem>
        </alinea>
        <alinea>
          <alineaitem>Aan de orde is de behandeling van:</alineaitem>
          <lijst>
            <alineaitem>het wetsvoorstel Zorg en Zekerheid (36470, nr. 2);</alineaitem>
            <alineaitem>de brief van de minister van Volksgezondheid.</alineaitem>
          </lijst>
        </alinea>
      </tekst>
      <activiteithoofd soort="Termijn">
        <activiteitdeel soort="Spreekbeurt" objectid="33333333-3333-3333-3333-333333333333">
          <tekst><alinea><alineaitem>DECOY-DEEL</alineaitem></alinea></tekst>
          <spreker soort="Tweede Kamerlid" objectid="{BECKERMAN_ID}">
            <fractie>SP</fractie>
            <aanhef>Mevrouw</aanhef>
            <verslagnaam>Beckerman</verslagnaam>
            <weergavenaam>Beckerman </weergavenaam>
            <voornaam>Sandra</voornaam>
            <achternaam>Beckerman</achternaam>
            <functie>lid Tweede Kamer</functie>
          </spreker>
          <markeertijdbegin>2025-03-04T14:05:10</markeertijdbegin>
          <markeertijdeind>2025-03-04T14:06:00</markeertijdeind>
          <activiteititem soort="Woordvoerder" objectid="44444444-4444-4444-4444-444444444444">
            <tekst><alinea><alineaitem>DECOY-ITEM</alineaitem></alinea></tekst>
            <woordvoerder objectid="55555555-5555-5555-5555-555555555555">
              <spreker soort="Tweede Kamerlid" objectid="{BECKERMAN_ID}">
                <fractie>SP</fractie>
                <weergavenaam>Beckerman</weergavenaam>
                <voornaam>Sandra</voornaam>
                <achternaam>Beckerman</achternaam>
                <functie>lid Tweede Kamer</functie>
              </spreker>
              <isvoorzitter>false</isvoorzitter>
              <tekst>
                <alinea>
                  <alineaitem>Mevrouw <nadruk type="Vet">Beckerman</nadruk> (SP):</alineaitem>
                </alinea>
                <alinea>
                  <alineaitem>Voorzitter, dit is een&#160;tekst met een soft&#173;hyphen en
                    twee   dubbele spaties.</alineaitem>
                </alinea>
                <alinea>
                  <alineaitem>   </alineaitem>
                </alinea>
              </tekst>
            </woordvoerder>
            <woordvoerder objectid="66666666-6666-6666-6666-666666666666">
              <spreker soort="Tweede Kamerlid" objectid="{BECKERMAN_ID}">
                <fractie>SP</fractie>
                <weergavenaam>Beckerman</weergavenaam>
              </spreker>
              <isvoorzitter>false</isvoorzitter>
              <tekst>
                <alinea><alineaitem>Tweede blok van dezelfde spreker.</alineaitem></alinea>
              </tekst>
              <interrumpant objectid="77777777-7777-7777-7777-777777777777">
                <spreker soort="Tweede Kamerlid" objectid="88888888-8888-8888-8888-888888888888">
                  <fractie objectid="99999999-9999-9999-9999-999999999999">
                    <naam>VVD</naam>
                    <afkorting>VVD</afkorting>
                  </fractie>
                  <aanhef>De heer</aanhef>
                  <weergavenaam>Mulder</weergavenaam>
                  <voornaam>Anne</voornaam>
                  <achternaam>Mulder</achternaam>
                  <functie>lid Tweede Kamer</functie>
                </spreker>
                <tekst>
                  <alinea>
                    <alineaitem>Voorzitter, hoe rijmt dat met de begroting?</alineaitem>
                  </alinea>
                </tekst>
              </interrumpant>
            </woordvoerder>
          </activiteititem>
        </activiteitdeel>
      </activiteithoofd>
    </activiteit>
  </vergadering>
</vlosCoreDocument>
"""


@pytest.fixture(scope="module")
def groot() -> ParsedVerslag:
    """Het grote plenaire verslag, één keer geparseerd."""
    return parse_verslag(GROOT.read_bytes())


@pytest.fixture(scope="module")
def klein() -> ParsedVerslag:
    """Het kleine commissieverslag, één keer geparseerd."""
    return parse_verslag(KLEIN.read_bytes())


def test_fixtures_zijn_echte_verslagen_van_de_verwachte_omvang() -> None:
    assert GROOT.stat().st_size > 800_000
    assert KLEIN.stat().st_size < 200_000


def test_groot_verslag_heeft_vergaderinggegevens(groot: ParsedVerslag) -> None:
    assert groot.titel == "26e vergadering, dinsdag 19 december 2023"
    assert groot.datum == date(2023, 12, 19)
    assert groot.vergaderjaar == "2023-2024"
    assert groot.zaal == "Plenaire zaal"
    assert groot.soort == "Plenair"


def test_groot_verslag_heeft_veel_units(groot: ParsedVerslag) -> None:
    assert len(groot.units) > 100
    assert {unit.soort for unit in groot.units} == {"spreker", "agendapunt_inleiding"}
    inleidingen = [unit for unit in groot.units if unit.soort == "agendapunt_inleiding"]
    assert inleidingen
    assert all(unit.spreker_id is None and unit.spreker_naam is None for unit in inleidingen)


def test_units_zijn_genormaliseerd_en_nooit_leeg(groot: ParsedVerslag) -> None:
    for unit in groot.units:
        assert unit.tekst.strip() == unit.tekst
        assert unit.tekst
        assert "\u00a0" not in unit.tekst
        assert "\u00ad" not in unit.tekst
        assert "  " not in unit.tekst


def test_bekend_lid_komt_met_fractie_erbij(groot: ParsedVerslag) -> None:
    paren = {(unit.spreker_naam, unit.spreker_fractie) for unit in groot.units}
    assert ("M. Koekkoek", "Volt") in paren
    assert ("Bosma", "PVV") in paren


def test_spreker_id_komt_uit_objectid(groot: ParsedVerslag) -> None:
    koekkoek = next(unit for unit in groot.units if unit.spreker_naam == "M. Koekkoek")
    assert koekkoek.spreker_id == UUID("8aba24dd-bd65-4606-b8f4-51c45fe723d9")
    assert koekkoek.spreker_functie == "lid Tweede Kamer"
    assert koekkoek.is_voorzitter is False


def test_voorzitter_wordt_herkend(groot: ParsedVerslag) -> None:
    voorzitters = [unit for unit in groot.units if unit.is_voorzitter]
    assert voorzitters
    assert all(unit.spreker_naam == "Bosma" for unit in voorzitters)


def test_agendapuntvelden_komen_uit_de_activiteit(groot: ParsedVerslag) -> None:
    unit = next(unit for unit in groot.units if unit.agendapunt_titel == "Najaarsnota 2023")
    assert unit.agendapunt_onderwerp == "de Najaarsnota 2023 (36470, nr. 1)"
    assert unit.parlisid == "2023A07618"
    assert unit.activiteit_soort == "Plenair debat"
    assert unit.tijd_begin is not None
    assert unit.tijd_eind is not None


def test_interrupties_staan_gemarkeerd_achter_de_spreekbeurt(groot: ParsedVerslag) -> None:
    met_interruptie = [unit for unit in groot.units if "[interruptie:" in unit.tekst]
    assert len(met_interruptie) > 10
    helder = next(
        unit
        for unit in met_interruptie
        if unit.spreker_naam == "Helder" and "Bosma (PVV)" in unit.tekst
    )
    regels = helder.tekst.split("\n")
    assert regels[-1].startswith("[interruptie: Bosma (PVV)]")
    # De interruptie hangt aan de spreker die aan het woord was, niet aan de interruptant.
    assert helder.spreker_fractie == "BBB"


def test_klein_commissieverslag_met_geneste_fractie(klein: ParsedVerslag) -> None:
    assert klein.soort == "Commissie"
    assert klein.datum == date(2024, 1, 30)
    assert klein.zaal == "Thorbeckezaal"
    assert 10 <= len(klein.units) < 100
    paren = {(unit.spreker_naam, unit.spreker_fractie) for unit in klein.units}
    # In dit verslag staat de fractie als <fractie><naam>D66</naam></fractie>.
    assert ("Paternotte", "D66") in paren
    assert any(unit.spreker_fractie is None for unit in klein.units)  # de minister
    assert any("[interruptie:" in unit.tekst for unit in klein.units)


def test_mini_xml_met_interruptie_lege_alinea_en_lijst() -> None:
    parsed = parse_verslag(MINI_XML.encode("utf-8"))

    assert parsed.titel == "Mini vergadering"
    assert parsed.datum == date(2025, 3, 4)
    assert parsed.vergaderjaar == "2024-2025"
    assert parsed.zaal == "Plenaire zaal"
    assert parsed.soort == "Plenair"
    assert [unit.soort for unit in parsed.units] == ["agendapunt_inleiding", "spreker"]

    inleiding, spreker = parsed.units
    assert inleiding.spreker_id is None
    assert inleiding.spreker_naam is None
    assert inleiding.spreker_fractie is None
    assert inleiding.is_voorzitter is False
    assert "het wetsvoorstel Zorg en Zekerheid (36470, nr. 2);" in inleiding.tekst
    assert "de brief van de minister van Volksgezondheid." in inleiding.tekst
    assert inleiding.agendapunt_titel == "Debat over de zorg"
    assert inleiding.agendapunt_onderwerp == "de zorg"
    assert inleiding.parlisid == "2025A01234"
    assert inleiding.tijd_begin == datetime(2025, 3, 4, 14, 5)
    assert inleiding.tijd_eind == datetime(2025, 3, 4, 14, 30)

    assert spreker.spreker_naam == "Beckerman"
    assert spreker.spreker_id == BECKERMAN_ID
    assert spreker.spreker_fractie == "SP"
    assert spreker.is_voorzitter is False
    assert spreker.activiteit_soort == "Plenair debat"
    assert spreker.tijd_begin == datetime(2025, 3, 4, 14, 5, 10)
    assert spreker.tijd_eind == datetime(2025, 3, 4, 14, 6)

    # De spreektekst komt uit woordvoerder/tekst, niet uit activiteitdeel of activiteititem.
    assert "DECOY-DEEL" not in spreker.tekst
    assert "DECOY-ITEM" not in spreker.tekst

    # Beide woordvoerders van dezelfde spreker zitten in één unit.
    assert "Mevrouw Beckerman (SP):" in spreker.tekst
    assert "Tweede blok van dezelfde spreker." in spreker.tekst

    # Whitespace, nbsp en soft hyphen zijn genormaliseerd; de lege alinea is weg.
    assert "een tekst met een softhyphen en twee dubbele spaties." in spreker.tekst
    assert "\u00a0" not in spreker.tekst
    assert "\u00ad" not in spreker.tekst
    assert "  " not in spreker.tekst

    # De interruptie staat achteraan en is aan de interruptant toegeschreven.
    assert spreker.tekst.split("\n")[-1] == (
        "[interruptie: Mulder (VVD)] Voorzitter, hoe rijmt dat met de begroting?"
    )


def test_bom_wordt_gestript() -> None:
    met_bom = b"\xef\xbb\xbf" + MINI_XML.encode("utf-8")
    parsed = parse_verslag(met_bom)
    assert parsed.titel == "Mini vergadering"
    assert len(parsed.units) == 2


def test_ontbrekende_datum_geeft_duidelijke_valueerror() -> None:
    zonder_datum = MINI_XML.replace("<datum>2025-03-04T00:00:00</datum>", "")
    with pytest.raises(ValueError, match="zonder datum"):
        parse_verslag(zonder_datum.encode("utf-8"))


def test_lege_of_kapotte_xml_geeft_valueerror() -> None:
    with pytest.raises(ValueError, match="leeg"):
        parse_verslag(b"   \n ")
    with pytest.raises(ValueError, match="ongeldige XML"):
        parse_verslag(b"<vlosCoreDocument>")


def test_document_zonder_vergadering_geeft_valueerror() -> None:
    with pytest.raises(ValueError, match="geen <vergadering>"):
        parse_verslag(f'<vlosCoreDocument xmlns="{NS}"/>'.encode())


def test_interruptie_zonder_spreker_of_fractie_verzint_geen_naam() -> None:
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<vlosCoreDocument xmlns="{NS}">
  <vergadering soort="Commissie">
    <titel>Zonder spreker</titel>
    <datum>2025-03-04T00:00:00</datum>
    <activiteit soort="Commissiedebat">
      <onderwerp>de zorg</onderwerp>
      <activiteithoofd soort="Termijn">
        <activiteitdeel soort="Spreekbeurt">
          <spreker soort="Tweede Kamerlid" objectid="{BECKERMAN_ID}">
            <fractie>SP</fractie>
            <weergavenaam>Beckerman</weergavenaam>
          </spreker>
          <activiteititem soort="Woordvoerder">
            <woordvoerder>
              <tekst>
                <alinea><alineaitem>Ik doe een beroep op de minister.</alineaitem></alinea>
              </tekst>
              <interrumpant>
                <tekst>
                  <alinea><alineaitem>Vanaf de tribune: wanneer dan?</alineaitem></alinea>
                </tekst>
              </interrumpant>
              <interrumpant>
                <spreker soort="Tweede Kamerlid" objectid="88888888-8888-8888-8888-888888888888">
                  <weergavenaam>Mulder</weergavenaam>
                </spreker>
                <tekst>
                  <alinea><alineaitem>En de begroting dan?</alineaitem></alinea>
                </tekst>
              </interrumpant>
            </woordvoerder>
          </activiteititem>
        </activiteitdeel>
      </activiteithoofd>
    </activiteit>
  </vergadering>
</vlosCoreDocument>
"""
    parsed = parse_verslag(xml.encode("utf-8"))

    (unit,) = parsed.units
    assert unit.spreker_naam == "Beckerman"
    assert unit.tekst.split("\n")[1:] == [
        "[interruptie: onbekende spreker] Vanaf de tribune: wanneer dan?",
        "[interruptie: Mulder] En de begroting dan?",
    ]
