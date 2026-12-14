"""Antwoordkwaliteit stress-test tegen een draaiende Wetvia-API.

Het script stuurt elke vraag uit een JSONL-bestand naar ``POST /api/chat`` met
mode ``cloud`` (de echte SSE-route), valideert de payload tegen het publieke
``VerifiedAnswer``-schema en meet daarna zelfstandig of het antwoord op de
aangeleverde bronnen is gebaseerd:

* een bronlabel of chunk dat niet is meegestuurd;
* een genoemd artikelnummer dat niet bij een geciteerde bron hoort;
* een getal dat niet in de geciteerde brontekst staat;
* te weinig inhoudelijke overlap tussen bewering en geciteerde bron;
* een samenvatting boven de 80 woorden;
* een antwoord dat niet in het Nederlands is;
* een status die niet bij de verwachte status van het item past;
* een fout- of time-outpad in plaats van een antwoord.

Deze checks vervangen geen menselijke juridische review. Ze maken wel zichtbaar
waar een model de aangeleverde bronnen niet volgt. Er wordt geen wettekst
verzonnen of toegevoegd: alle brontekst komt uit de API-respons.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from wetvia.answer import VerifiedAnswer

Status = Literal["beantwoord", "onzeker", "buiten_scope"]

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_TIMEOUT_SECONDS = 180.0
MIN_CONTENT_TOKEN_LENGTH = 4
SUMMARY_WORD_LIMIT = 80
DEFAULT_REPORT_DIR = Path("reports")

_ARTIKEL_PATTERN = re.compile(r"artikel\s+(\d+[a-zA-Z]?)", re.IGNORECASE)
_NUMBER_PATTERN = re.compile(r"\d[\d.,]*")
_DUTCH_MARKERS = frozenset(
    {
        "de",
        "het",
        "een",
        "van",
        "en",
        "dat",
        "die",
        "is",
        "niet",
        "voor",
        "met",
        "op",
        "te",
        "zijn",
        "kan",
        "je",
        "wordt",
        "mag",
        "moet",
    }
)
_ENGLISH_MARKERS = frozenset({"the", "and", "your", "are", "for", "with", "this", "which"})
_STOPWORDS = frozenset(
    {
        "aan",
        "als",
        "bij",
        "dan",
        "dat",
        "deze",
        "die",
        "dit",
        "een",
        "eens",
        "geen",
        "heeft",
        "het",
        "hier",
        "hoe",
        "hun",
        "kan",
        "maar",
        "maakt",
        "meer",
        "met",
        "moet",
        "naar",
        "niet",
        "nog",
        "ook",
        "over",
        "per",
        "voor",
        "want",
        "was",
        "wat",
        "wel",
        "welke",
        "wordt",
        "worden",
        "zijn",
        "zoals",
        "zonder",
    }
)


class StressItem(BaseModel):
    """One stress question with its behavioural expectation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1)
    vraag: str = Field(min_length=1)
    categorie: str = Field(min_length=1)
    peildatum: date
    verwachte_status: Status | None = None
    notitie: str = ""


class SourceCard(BaseModel):
    """The SSE source card fields that the grounding checks use."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    label: str
    chunk_id: UUID
    tekst: str
    artikel: str | None = None


class ChatCapture(BaseModel):
    """Raw events received for one question."""

    model_config = ConfigDict(extra="forbid")

    sources: list[SourceCard] = Field(default_factory=list)
    answer: VerifiedAnswer | None = None
    error_message: str | None = None
    done: bool = False


@dataclass(frozen=True, slots=True)
class ItemResult:
    """Measured outcome plus independent source-grounding checks for one item."""

    item: StressItem
    latency_seconds: float
    status_code: int
    capture: ChatCapture
    schema_valid: bool
    schema_error: str | None
    hard_failure: str | None
    unknown_citations: tuple[str, ...]
    article_mismatches: tuple[str, ...]
    unsupported_numbers: tuple[str, ...]
    support_ratios: tuple[float, ...]
    summary_words: int
    language: str
    claims_removed: bool
    status_downgraded: bool

    @property
    def status(self) -> Status | None:
        return self.capture.answer.status if self.capture.answer is not None else None

    @property
    def mean_support(self) -> float | None:
        if not self.support_ratios:
            return None
        return sum(self.support_ratios) / len(self.support_ratios)


def _word_tokens(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]{2,}", text.lower())


def _content_tokens(text: str) -> list[str]:
    return [
        token
        for token in _word_tokens(text)
        if len(token) >= MIN_CONTENT_TOKEN_LENGTH and token not in _STOPWORDS
    ]


def _looks_dutch(text: str) -> bool:
    tokens = set(_word_tokens(text))
    return len(tokens & _DUTCH_MARKERS) >= len(tokens & _ENGLISH_MARKERS)


def _normalize_number(value: str) -> str:
    return value.rstrip(".,").replace(".", "").replace(",", ".")


def _numbers_in(text: str) -> set[str]:
    values = {_normalize_number(match) for match in _NUMBER_PATTERN.findall(text)}
    values |= set(re.findall(r"\d+", text))
    return {value for value in values if value}


def _unsupported_numbers(point_text: str, cited_text: str) -> tuple[str, ...]:
    source_numbers = _numbers_in(cited_text)
    return tuple(
        match
        for match in _NUMBER_PATTERN.findall(point_text)
        if _normalize_number(match) and _normalize_number(match) not in source_numbers
    )


def load_stress_dataset(path: Path) -> list[StressItem]:
    """Read the stress set; blank lines and ``#`` comments are allowed."""
    items: list[StressItem] = []
    seen: set[str] = set()
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            parsed: Any = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: ongeldige JSON ({exc.msg})") from exc
        if not isinstance(parsed, dict):
            raise ValueError(f"{path}:{line_number}: is geen JSON-object")
        item = StressItem.model_validate(parsed)
        if item.id in seen:
            raise ValueError(f"{path}:{line_number}: dubbele id {item.id!r}")
        seen.add(item.id)
        items.append(item)
    if not items:
        raise ValueError(f"{path}: bevat geen items")
    return items


async def _post_chat(
    client: httpx.AsyncClient,
    base_url: str,
    item: StressItem,
    mode: str,
) -> tuple[int, ChatCapture, float]:
    payload = {
        "messages": [{"role": "user", "content": item.vraag}],
        "peildatum": item.peildatum.isoformat(),
        "mode": mode,
    }
    capture = ChatCapture()
    started = time.perf_counter()
    async with client.stream("POST", f"{base_url}/api/chat", json=payload) as response:
        status_code = response.status_code
        if status_code != 200:
            body = (await response.aread()).decode("utf-8", errors="replace")
            capture.error_message = f"HTTP {status_code}: {body[:500]}"
            return status_code, capture, time.perf_counter() - started
        event_name = ""
        async for line in response.aiter_lines():
            if line.startswith("event:"):
                event_name = line.removeprefix("event:").strip()
                continue
            if not line.startswith("data:"):
                continue
            raw = line.removeprefix("data:").strip()
            if not raw:
                continue
            parsed: Any = json.loads(raw)
            if event_name == "sources":
                capture.sources = [
                    SourceCard(
                        label=card["label"],
                        chunk_id=UUID(card["chunk_id"]),
                        tekst=card["tekst"],
                        artikel=(card.get("metadata") or {}).get("artikel"),
                    )
                    for card in parsed["sources"]
                ]
            elif event_name == "answer":
                try:
                    capture.answer = VerifiedAnswer.model_validate(parsed["answer"])
                except ValidationError as exc:
                    capture.error_message = f"schema: {exc}"
            elif event_name == "error":
                capture.error_message = str(parsed.get("message", ""))
            elif event_name == "done":
                capture.done = True
    return status_code, capture, time.perf_counter() - started


def _evaluate(
    item: StressItem, status_code: int, capture: ChatCapture, latency: float
) -> ItemResult:
    answer = capture.answer
    hard_failure: str | None = None
    if status_code != 200:
        hard_failure = "http"
    elif answer is None and capture.error_message:
        hard_failure = "schema" if capture.error_message.startswith("schema:") else "error-event"
    elif answer is None:
        hard_failure = "no-answer"
    elif not capture.done:
        hard_failure = "no-done"

    by_id = {source.chunk_id: source for source in capture.sources}
    unknown_citations: list[str] = []
    article_mismatches: list[str] = []
    unsupported_numbers: list[str] = []
    support_ratios: list[float] = []
    summary_words = 0
    language = "onbekend"
    claims_removed = False
    status_downgraded = False

    if answer is not None:
        summary_words = len(answer.samenvatting.split())
        language = "nl" if _looks_dutch(answer.samenvatting) else "niet-nl"
        claims_removed = any(
            "weggelaten" in caveat.lower() for caveat in answer.voorbehouden
        ) or any("removed" in note for note in answer.verifier_notes)
        status_downgraded = any(
            "status" in note and "uncertain" in note for note in answer.verifier_notes
        )
        for point in answer.punten:
            cited = [by_id[source_id] for source_id in point.bron_ids if source_id in by_id]
            unknown_citations.extend(
                str(source_id) for source_id in point.bron_ids if source_id not in by_id
            )
            if not cited:
                continue
            cited_text = "\n".join(source.tekst for source in cited)
            cited_artikels = {source.artikel.lower() for source in cited if source.artikel}
            for match in _ARTIKEL_PATTERN.findall(point.tekst):
                if match.lower() in cited_artikels:
                    continue
                if re.search(rf"artikel\s+{re.escape(match)}\b", cited_text, re.IGNORECASE):
                    continue
                article_mismatches.append(match)
            unsupported_numbers.extend(_unsupported_numbers(point.tekst, cited_text))
            tokens = _content_tokens(point.tekst)
            if tokens:
                source_tokens = set(_word_tokens(cited_text))
                support_ratios.append(
                    sum(1 for token in tokens if token in source_tokens) / len(tokens)
                )

    if unknown_citations:
        hard_failure = hard_failure or "unknown-citation"
    if (
        answer is not None
        and item.verwachte_status is not None
        and answer.status != item.verwachte_status
    ):
        hard_failure = hard_failure or "status-mismatch"
    if summary_words > SUMMARY_WORD_LIMIT:
        hard_failure = hard_failure or "summary-too-long"
    if language == "niet-nl":
        hard_failure = hard_failure or "not-dutch"

    return ItemResult(
        item=item,
        latency_seconds=latency,
        status_code=status_code,
        capture=capture,
        schema_valid=answer is not None,
        schema_error=capture.error_message if answer is None else None,
        hard_failure=hard_failure,
        unknown_citations=tuple(unknown_citations),
        article_mismatches=tuple(dict.fromkeys(article_mismatches)),
        unsupported_numbers=tuple(dict.fromkeys(unsupported_numbers)),
        support_ratios=tuple(support_ratios),
        summary_words=summary_words,
        language=language,
        claims_removed=claims_removed,
        status_downgraded=status_downgraded,
    )


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _aggregate(results: list[ItemResult]) -> dict[str, object]:
    ratios = [ratio for result in results for ratio in result.support_ratios]
    return {
        "items": len(results),
        "hard_failures": sum(1 for result in results if result.hard_failure),
        "status_mismatches": sum(
            1 for result in results if result.hard_failure == "status-mismatch"
        ),
        "schema_invalid": sum(1 for result in results if not result.schema_valid),
        "error_events": sum(
            1 for result in results if result.hard_failure in {"error-event", "http", "no-answer"}
        ),
        "claims_removed": sum(1 for result in results if result.claims_removed),
        "status_downgraded": sum(1 for result in results if result.status_downgraded),
        "points_with_article_mismatch": sum(1 for result in results if result.article_mismatches),
        "points_with_unsupported_numbers": sum(
            1 for result in results if result.unsupported_numbers
        ),
        "not_dutch": sum(1 for result in results if result.language == "niet-nl"),
        "mean_support_ratio": _mean(ratios),
        "min_support_ratio": min(ratios) if ratios else None,
        "mean_latency_seconds": _mean([result.latency_seconds for result in results]),
        "max_latency_seconds": max((result.latency_seconds for result in results), default=None),
        "statuses": {
            status: sum(1 for result in results if result.status == status)
            for status in ("beantwoord", "onzeker", "buiten_scope")
        },
    }


def _answer_text(result: ItemResult) -> str:
    answer = result.capture.answer
    if answer is None:
        return result.capture.error_message or "geen antwoord"
    lines = [f"status={answer.status} | {answer.samenvatting}"]
    for point in answer.punten:
        lines.append(f"- {point.tekst}")
    for caveat in answer.voorbehouden:
        lines.append(f"voorbehoud: {caveat}")
    for note in answer.verifier_notes:
        lines.append(f"verifier: {note}")
    return "\n".join(lines)


def _percent(value: object) -> str:
    if isinstance(value, float):
        return f"{value * 100:.0f}%"
    return "n.v.t."


def _markdown(model_label: str, base_url: str, mode: str, results: list[ItemResult]) -> str:
    aggregate = _aggregate(results)
    lines = [
        f"# Antwoord-stresstest — {model_label}",
        "",
        f"- API: `{base_url}` (mode `{mode}`)",
        f"- Items: {aggregate['items']}",
        f"- Harde fouten: {aggregate['hard_failures']}",
        f"- Schema ongeldig: {aggregate['schema_invalid']}",
        f"- Foutpad in plaats van antwoord: {aggregate['error_events']}",
        f"- Statuswijziging door de verifier: {aggregate['status_downgraded']}",
        f"- Beweringen weggehaald door de verifier: {aggregate['claims_removed']}",
        "- Punten met een artikelnummer buiten de bron: "
        f"{aggregate['points_with_article_mismatch']}",
        f"- Punten met een getal buiten de bron: {aggregate['points_with_unsupported_numbers']}",
        f"- Antwoorden niet in het Nederlands: {aggregate['not_dutch']}",
        f"- Gemiddelde brondekking per punt: {_percent(aggregate['mean_support_ratio'])}",
        f"- Laagste brondekking per punt: {_percent(aggregate['min_support_ratio'])}",
        f"- Gemiddelde latentie: {aggregate['mean_latency_seconds']}s",
        f"- Hoogste latentie: {aggregate['max_latency_seconds']}s",
        f"- Statussen: {aggregate['statuses']}",
        "",
        "## Per item",
        "",
        "| id | cat | verwacht | status | fout | dekking | art. | getal | verwijderd | s |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for result in results:
        lines.append(
            "| {id} | {cat} | {expected} | {status} | {failure} | {support} "
            "| {artikel} | {number} | {removed} | {seconds:.1f} |".format(
                id=result.item.id,
                cat=result.item.categorie,
                expected=result.item.verwachte_status or "-",
                status=result.status or "-",
                failure=result.hard_failure or "-",
                support=_percent(result.mean_support),
                artikel=",".join(result.article_mismatches) or "-",
                number=",".join(result.unsupported_numbers) or "-",
                removed="ja" if result.claims_removed else "-",
                seconds=result.latency_seconds,
            )
        )
    lines.extend(["", "## Antwoorden", ""])
    for result in results:
        lines.extend(
            [
                f"### {result.item.id}",
                "",
                f"Vraag: {result.item.vraag}",
                "",
                "```",
                _answer_text(result),
                "```",
                "",
            ]
        )
    return "\n".join(lines)


def _json_report(model_label: str, base_url: str, mode: str, results: list[ItemResult]) -> str:
    payload = {
        "model": model_label,
        "base_url": base_url,
        "mode": mode,
        "aggregate": _aggregate(results),
        "items": [
            {
                "id": result.item.id,
                "categorie": result.item.categorie,
                "vraag": result.item.vraag,
                "peildatum": result.item.peildatum.isoformat(),
                "verwachte_status": result.item.verwachte_status,
                "status": result.status,
                "hard_failure": result.hard_failure,
                "schema_valid": result.schema_valid,
                "schema_error": result.schema_error,
                "latency_seconds": round(result.latency_seconds, 3),
                "unknown_citations": list(result.unknown_citations),
                "article_mismatches": list(result.article_mismatches),
                "unsupported_numbers": list(result.unsupported_numbers),
                "support_ratios": [round(ratio, 3) for ratio in result.support_ratios],
                "summary_words": result.summary_words,
                "language": result.language,
                "claims_removed": result.claims_removed,
                "status_downgraded": result.status_downgraded,
                "sources": [source.label for source in result.capture.sources],
                "answer": (
                    result.capture.answer.model_dump(mode="json")
                    if result.capture.answer is not None
                    else None
                ),
                "error_message": result.capture.error_message,
            }
            for result in results
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


async def run_stress(
    *,
    base_url: str,
    dataset: Path,
    mode: str,
    model_label: str,
    limit: int | None,
    timeout: float,
) -> list[ItemResult]:
    items = load_stress_dataset(dataset)
    if limit is not None:
        items = items[:limit]
    results: list[ItemResult] = []
    async with httpx.AsyncClient(timeout=timeout) as client:
        for index, item in enumerate(items, start=1):
            try:
                status_code, capture, latency = await _post_chat(client, base_url, item, mode)
            except httpx.HTTPError as exc:
                status_code, capture, latency = (
                    0,
                    ChatCapture(error_message=f"{type(exc).__name__}: {exc}"),
                    0.0,
                )
            result = _evaluate(item, status_code, capture, latency)
            results.append(result)
            print(
                f"[{index}/{len(items)}] {item.id}: status={result.status} "
                f"failure={result.hard_failure} dekking={_percent(result.mean_support)} "
                f"{result.latency_seconds:.1f}s",
                flush=True,
            )
    return results


def main(argv: list[str] | None = None) -> int:
    """Run the stress set against one API and write Markdown and JSON reports."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--mode", default="cloud")
    parser.add_argument("--model-label", default="onbekend")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--md-out", type=Path, default=None)
    parser.add_argument(
        "--fail-on-hard-failure",
        action="store_true",
        help="Exit nonzero when at least one item has a hard failure.",
    )
    args = parser.parse_args(argv)

    results = asyncio.run(
        run_stress(
            base_url=args.base_url,
            dataset=args.dataset,
            mode=args.mode,
            model_label=args.model_label,
            limit=args.limit,
            timeout=args.timeout,
        )
    )
    stem = f"answer-stress-{_slug(args.model_label)}"
    json_out: Path = args.json_out or args.report_dir / f"{stem}.json"
    md_out: Path = args.md_out or args.report_dir / f"{stem}.md"
    json_out.parent.mkdir(parents=True, exist_ok=True)
    md_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(
        _json_report(args.model_label, args.base_url, args.mode, results), encoding="utf-8"
    )
    md_out.write_text(
        _markdown(args.model_label, args.base_url, args.mode, results), encoding="utf-8"
    )

    aggregate = _aggregate(results)
    print(json.dumps(aggregate, indent=2, ensure_ascii=False))
    print(f"rapport: {md_out} en {json_out}")
    if args.fail_on_hard_failure and aggregate["hard_failures"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
