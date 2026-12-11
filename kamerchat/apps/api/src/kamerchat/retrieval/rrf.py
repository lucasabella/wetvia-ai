"""Reciproque rangfusie (RRF): meerdere ranglijsten optellen tot één ordening.

De functie is puur en doet geen I/O, zodat de fusie los van Postgres te testen
is. De rang telt vanaf 1; een chunk op rang ``r`` levert ``1 / (k + r)`` op.
"""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

#: Standaard dempingsconstante uit het RRF-papier (Cormack et al., 2009).
DEFAULT_K = 60


def rrf_fuse(rankings: Sequence[Sequence[UUID]], *, k: int = DEFAULT_K) -> list[tuple[UUID, float]]:
    """Fuseer ranglijsten met reciproque rangfusie.

    Elke lijst is van meest naar minst relevant gesorteerd. Een chunk die op
    rang ``r`` (vanaf 1) in een lijst staat, draagt ``1 / (k + r)`` bij; de
    bijdragen uit alle lijsten worden per chunk opgeteld.

    Staat een chunk twee keer in dezelfde lijst, dan telt alleen de eerste
    vermelding mee: de rang is de positie in de lijst, niet het aantal keren
    dat een chunk voorkomt.

    :param rankings: ranglijsten met chunk-id's, elk van hoog naar laag.
    :param k: dempingsconstante; hoger betekent vlakkere scores.
    :return: ``(chunk_id, score)``-paren, hoogste score eerst. Bij een gelijke
        score wordt op UUID-tekst gesorteerd, zodat de uitkomst deterministisch
        is en niet van de invoervolgorde afhangt.
    :raises ValueError: als ``k`` negatief is.
    """
    if k < 0:
        raise ValueError("k moet niet-negatief zijn")

    scores: dict[UUID, float] = {}
    for ranking in rankings:
        gezien: set[UUID] = set()
        for rang, chunk_id in enumerate(ranking, start=1):
            if chunk_id in gezien:
                continue
            gezien.add(chunk_id)
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rang)

    return sorted(scores.items(), key=lambda paar: (-paar[1], str(paar[0])))


__all__ = ["DEFAULT_K", "rrf_fuse"]
