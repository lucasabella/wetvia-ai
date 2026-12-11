"""De RRF-fusie is een pure functie; hier staan de bekende waarden."""

from __future__ import annotations

from uuid import UUID

import pytest

from kamerchat.retrieval.rrf import DEFAULT_K, rrf_fuse

A = UUID("00000000-0000-0000-0000-00000000000a")
B = UUID("00000000-0000-0000-0000-00000000000b")
C = UUID("00000000-0000-0000-0000-00000000000c")


def test_een_lijst_geeft_1_op_k_plus_rang() -> None:
    """Rang 1 levert 1/61, rang 2 levert 1/62: de bekende RRF-waarden."""
    fusie = rrf_fuse([[A, B]])

    assert [chunk_id for chunk_id, _ in fusie] == [A, B]
    assert fusie[0][1] == pytest.approx(1 / 61)
    assert fusie[0][1] == pytest.approx(0.01639344262295082)
    assert fusie[1][1] == pytest.approx(1 / 62)


def test_scores_uit_twee_lijsten_tellen_op() -> None:
    """Een chunk die in beide lijsten staat, krijgt de som van beide bijdragen."""
    fusie = rrf_fuse([[A, B], [B, A]])
    scores = dict(fusie)

    assert scores[A] == pytest.approx(1 / 61 + 1 / 62)
    assert scores[B] == pytest.approx(1 / 62 + 1 / 61)
    # Gelijke score: dan beslist de UUID, niet de invoervolgorde.
    assert [chunk_id for chunk_id, _ in fusie] == [A, B]


def test_k_dempt_de_scores() -> None:
    """Een grotere k maakt de staart relatief zwaarder, alle scores dalen."""
    fusie = rrf_fuse([[A, B, C]], k=10)

    assert [score for _, score in fusie] == pytest.approx([1 / 11, 1 / 12, 1 / 13])
    assert DEFAULT_K == 60


def test_ontbrekende_lijsten_en_lege_lijsten() -> None:
    """Geen lijsten of alleen lege lijsten levert een lege fusie op."""
    assert rrf_fuse([]) == []
    assert rrf_fuse([[], []]) == []


def test_dubbele_vermelding_in_een_lijst_telt_een_keer() -> None:
    """De rang komt uit de positie; een herhaling verderop telt niet mee."""
    fusie = rrf_fuse([[A, A, B]])

    assert [chunk_id for chunk_id, _ in fusie] == [A, B]
    assert fusie[0][1] == pytest.approx(1 / 61)
    assert fusie[1][1] == pytest.approx(1 / 63)


def test_volgorde_van_lijsten_maakt_niet_uit() -> None:
    """De fusie is commutatief: de volgorde van de lijsten verandert niets."""
    eerste = rrf_fuse([[A, B], [C, A]])
    tweede = rrf_fuse([[C, A], [A, B]])

    assert eerste == tweede


def test_negatieve_k_is_een_fout() -> None:
    """Een negatieve k zou scores boven 1 geven; dat weigeren we."""
    with pytest.raises(ValueError, match="k moet niet-negatief zijn"):
        rrf_fuse([[A]], k=-1)
