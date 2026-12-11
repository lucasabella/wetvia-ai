"""Query-analyse: harde filters uit een gewone vraag."""

from __future__ import annotations

from datetime import date

from kamerchat.llm.adapters.fake import FakeLlm
from kamerchat.query.analyse import analyseer


async def test_jaartal_wordt_periode() -> None:
    plan = await analyseer("Wat zei Wilders over asiel in 2024?", vandaag=date(2026, 12, 4))
    assert plan.filters.van == date(2024, 1, 1)
    assert plan.filters.tot == date(2024, 12, 31)
    assert "2024" not in plan.zoektekst
    assert plan.filters.spreker is None  # zonder LLM geen naamresolutie


async def test_fractie_uit_afkorting() -> None:
    plan = await analyseer("Wat was het standpunt van D66 over de spreidingswet?")
    assert plan.filters.fractie == "D66"
    assert "D66" not in plan.zoektekst


async def test_jaarreeks() -> None:
    plan = await analyseer("Wat gebeurde er in 2023-2024 met stikstof?")
    assert plan.filters.van == date(2023, 1, 1)
    assert plan.filters.tot == date(2024, 12, 31)


async def test_llm_levert_spreker_en_wordt_geresolveerd() -> None:
    llm = FakeLlm(
        antwoorden='{"spreker": "Wilders", "fractie": null, "van": null, "tot": null, '
        '"zoektekst": "asiel"}'
    )

    async def resolve(naam: str) -> str | None:
        return "Geert Wilders" if naam.lower() == "wilders" else None

    plan = await analyseer("Wat zei Wilders over asiel?", llm=llm, resolve_spreker=resolve)
    assert plan.filters.spreker == "Geert Wilders"
    assert plan.uitleg.startswith("spreker=")


async def test_kapotte_llm_blokkeert_niet() -> None:
    llm = FakeLlm(antwoorden="dit is geen json")
    plan = await analyseer("Wat zei Wilders over asiel in 2024?", llm=llm)
    assert plan.filters.van == date(2024, 1, 1)
    assert plan.zoektekst


async def test_geen_enkele_aanwijzing() -> None:
    plan = await analyseer("Wat is er gezegd over de begroting?")
    assert plan.filters == plan.filters.__class__()
    assert plan.zoektekst
