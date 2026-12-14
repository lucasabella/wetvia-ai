"""Vergelijk meerdere cloudmodellen op de antwoord-stresstest.

Waarom dit naast ``answer_stress.py`` bestaat: de Mistral-API levert bij de
reasoning-modellen (GLM, DeepSeek) de inhoud als lijst van onderdelen
(`thinking` + `text`) in plaats van één string. De productadapters in
``wetvia.llm.adapters`` gaan uit van een string en geven bij zo'n payload een
lege tekst terug. Dit script praat daarom zelf met de OpenAI-compatibele API en
haalt alleen de `text`-onderdelen eruit, zodat de kwaliteit van het model
gemeten kan worden met dezelfde retrieval, prompts, hetzelfde
``AnswerV1``-schema en dezelfde citatieverifier als de echte pipeline.

Elk model krijgt precies dezelfde bronnen: de retriever wordt per vraag
vastgelegd en herhaalt daarna hetzelfde resultaat voor de volgende modellen.

De uitslag is een gedragsmeting op een niet juridisch gecontroleerde set, geen
goedkeuring van de antwoorden.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TypeVar, cast
from uuid import UUID

import httpx
from pydantic import BaseModel, ValidationError

from wetvia.answer import AnswerPipeline, Utf8ByteUpperBoundCounter
from wetvia.bootstrap import open_retriever
from wetvia.config import Settings
from wetvia.llm import ChatMessage, StreamMetrics
from wetvia.retrieval import RegulationCoverage, Retriever, ScoredChunk, SearchMode, SourceDocument
from wetvia_eval.answer_stress import (
    DEFAULT_TIMEOUT_SECONDS,
    ChatCapture,
    ItemResult,
    SourceCard,
    StressItem,
    _aggregate,
    _evaluate,
    _percent,
    load_stress_dataset,
)

ModelT = TypeVar("ModelT", bound=BaseModel)

DEFAULT_MAX_TOKENS = 16000
DEFAULT_REPORT_DIR = Path("reports")
_SCHEMA_REJECTED = frozenset({400, 422})


@dataclass(frozen=True, slots=True)
class CloudModel:
    """One API model with its administratieve prijs per miljoen tokens."""

    model_id: str
    label: str
    input_usd_per_million: float
    output_usd_per_million: float
    note: str = ""


# Aliassen uit de Mistral-documentatie wijzen naar hetzelfde model; per familie
# staat hier één regel, met de aliassen in de notitie.
CHINESE_MODELS: tuple[CloudModel, ...] = (
    CloudModel(
        "zai-glm-5-3-flash",
        "glm-5.3-flash",
        0.15,
        0.50,
        "aliassen: geen",
    ),
    CloudModel(
        "deepseek-v4-1-flash-1017",
        "deepseek-v4.1-flash",
        0.30,
        1.20,
        "aliassen: geen",
    ),
    CloudModel(
        "zai-glm-5-3",
        "glm-5.3",
        1.40,
        4.40,
        "aliassen: zai-glm-5, zai-glm-latest",
    ),
    CloudModel(
        "zai-glm-5-4",
        "glm-5.4",
        1.40,
        4.40,
        "aliassen: geen",
    ),
    CloudModel(
        "glm-5-latest",
        "glm-5-latest",
        0.0,
        0.0,
        "alias zonder eigen documentatiepagina; prijs niet gepubliceerd",
    ),
)


REFERENCE_MODELS: tuple[CloudModel, ...] = (
    CloudModel(
        "ministral-3b-latest",
        "ministral-3b",
        0.10,
        0.10,
        "goedkoopste model van de API; referentie",
    ),
    CloudModel(
        "mistral-medium-latest",
        "mistral-medium",
        0.0,
        0.0,
        "huidige standaard; prijs staat niet op de prijspagina",
    ),
)


class _SchemaRejectedError(RuntimeError):
    """The server refused the strict JSON schema for this call."""


def _text_from_content(content: object) -> str:
    """Read the answer text; reasoning models return a list of typed parts."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for part in content:
        if isinstance(part, dict) and part.get("type") == "text":
            text = part.get("text")
            if isinstance(text, str):
                parts.append(text)
    return "".join(parts)


def _label_enum(schema: type[BaseModel]) -> set[str]:
    """Collect the literal citation labels from a generated draft schema."""
    try:
        encoded = schema.model_json_schema()
    except Exception:  # pragma: no cover - a schema that cannot be rendered is fatal elsewhere
        return set()
    labels: set[str] = set()

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "enum" and isinstance(value, list):
                    labels.update(item for item in value if isinstance(item, str))
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(encoded)
    return {label for label in labels if label.startswith("[")}


def _repair_label(value: object, labels: set[str]) -> str:
    """Turn ``"3"``, ``3`` or ``" 3 "`` into ``"[3]"`` when that label exists."""
    text = str(value).strip()
    candidate = text if text.startswith("[") else f"[{text}]"
    return candidate if candidate in labels else str(value)


def _finish_reason(payload: dict[str, object]) -> str:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    first = choices[0]
    if not isinstance(first, dict):
        return ""
    reason = first.get("finish_reason")
    return reason if isinstance(reason, str) else ""


class ContentPartsProvider:
    """Minimal OpenAI-compatible provider that understands reasoning payloads."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str,
        client: httpx.AsyncClient,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        normalize_labels: bool = False,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._model = model
        self._api_key = api_key
        self._client = client
        self._max_tokens = max_tokens
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.reasoning_tokens = 0
        self.last_validation_error: str | None = None
        self.normalize_labels = normalize_labels
        self.label_normalizations = 0

    async def chat(
        self,
        messages: Sequence[ChatMessage],
        schema: type[ModelT] | None,
        stream: bool,
        temperature: float,
        *,
        on_metrics: Callable[[StreamMetrics], None] | None = None,
    ) -> ModelT | str | AsyncIterator[str]:
        """Return validated JSON for a schema, or plain text without one."""
        if stream:
            raise NotImplementedError("de vergelijking meet alleen niet-streamende calls")
        if schema is None:
            return await self._post(messages, temperature, None)
        encoded_schema = json.dumps(schema.model_json_schema(), separators=(",", ":"))
        response_format: dict[str, object] = {
            "type": "json_schema",
            "json_schema": {"name": "answer", "schema": schema.model_json_schema(), "strict": True},
        }
        instruction = ChatMessage(
            role="system",
            content=f"Reply with JSON only. JSON schema: {encoded_schema}",
        )
        # DeepSeek rejects this schema as json_schema but accepts json_object, so
        # the validation retry must keep the mode that the server accepted.
        json_object_mode = False
        try:
            raw = await self._post(messages, temperature, response_format)
        except _SchemaRejectedError:
            json_object_mode = True
            raw = await self._post((instruction, *messages), temperature, {"type": "json_object"})
        recovered = self._recover(schema, raw)
        if recovered is not None:
            return recovered
        try:
            return schema.model_validate_json(raw)
        except ValidationError:
            retry = (
                *messages,
                ChatMessage(
                    role="user",
                    content=(
                        "Je vorige antwoord was geen geldige JSON volgens het schema. "
                        "Geef uitsluitend het JSON-object."
                    ),
                ),
            )
            if json_object_mode:
                raw = await self._post((instruction, *retry), temperature, {"type": "json_object"})
            else:
                try:
                    raw = await self._post(retry, temperature, response_format)
                except _SchemaRejectedError:
                    json_object_mode = True
                    raw = await self._post(
                        (instruction, *retry), temperature, {"type": "json_object"}
                    )
            try:
                return schema.model_validate_json(raw)
            except ValidationError as second_error:
                recovered = self._recover(schema, raw)
                if recovered is not None:
                    return recovered
                self.last_validation_error = str(second_error)[:400]
                raise

    def _recover(self, schema: type[ModelT], raw: str) -> ModelT | None:
        """Retry with citation labels in the exact shape the schema expects.

        Some models write ``"3"`` where the schema enumerates ``"[3]"``. Only the
        label spelling is repaired; every other field must still validate.
        """
        if not self.normalize_labels:
            return None
        labels = _label_enum(schema)
        if not labels:
            return None
        try:
            parsed: object = json.loads(raw)
        except json.JSONDecodeError:
            return None
        if not isinstance(parsed, dict):
            return None
        points = parsed.get("punten")
        changed = False
        if isinstance(points, list):
            for point in points:
                if not isinstance(point, dict):
                    continue
                ids = point.get("bron_ids")
                if not isinstance(ids, list):
                    continue
                repaired = [_repair_label(value, labels) for value in ids]
                if repaired != ids:
                    point["bron_ids"] = repaired
                    changed = True
        if not changed:
            return None
        try:
            model = schema.model_validate(parsed)
        except ValidationError:
            return None
        self.label_normalizations += 1
        return model

    async def _post(
        self,
        messages: Sequence[ChatMessage],
        temperature: float,
        response_format: dict[str, object] | None,
    ) -> str:
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [dict(message) for message in messages],
            "temperature": temperature,
            "max_tokens": self._max_tokens,
        }
        if response_format is not None:
            payload["response_format"] = response_format
        response = await self._client.post(
            self._url,
            json=payload,
            headers={"Authorization": f"Bearer {self._api_key}"},
        )
        attempts = 0
        while response.status_code in {429, 500, 502, 503, 504} and attempts < 3:
            attempts += 1
            await asyncio.sleep(2.0 * attempts)
            response = await self._client.post(
                self._url,
                json=payload,
                headers={"Authorization": f"Bearer {self._api_key}"},
            )
        strict = response_format is not None and "json_schema" in response_format
        if strict and response.status_code in _SCHEMA_REJECTED:
            raise _SchemaRejectedError(response.text[:200])
        response.raise_for_status()
        parsed = cast(dict[str, object], response.json())
        self._record_usage(parsed)
        choices = parsed.get("choices")
        if not isinstance(choices, list) or not choices:
            raise RuntimeError("antwoord zonder choices")
        message = choices[0].get("message") if isinstance(choices[0], dict) else None
        if not isinstance(message, dict):
            raise RuntimeError("antwoord zonder message")
        text = _text_from_content(message.get("content"))
        if not text:
            reason = _finish_reason(parsed)
            raise RuntimeError(
                f"geen tekstinhoud (finish_reason={reason or 'onbekend'}, "
                f"max_tokens={self._max_tokens})"
            )
        return text

    def _record_usage(self, payload: dict[str, object]) -> None:
        usage = payload.get("usage")
        if not isinstance(usage, dict):
            return
        prompt = usage.get("prompt_tokens")
        completion = usage.get("completion_tokens")
        details = usage.get("completion_tokens_details")
        reasoning = details.get("reasoning_tokens") if isinstance(details, dict) else None
        if isinstance(prompt, int):
            self.prompt_tokens += prompt
        if isinstance(completion, int):
            self.completion_tokens += completion
        if isinstance(reasoning, int):
            self.reasoning_tokens += reasoning

    def cost_usd(self, model: CloudModel) -> float | None:
        """Return the measured spend for this run, or ``None`` without a price."""
        if model.input_usd_per_million <= 0 and model.output_usd_per_million <= 0:
            return None
        return (
            self.prompt_tokens * model.input_usd_per_million
            + self.completion_tokens * model.output_usd_per_million
        ) / 1_000_000


class ReplayingRetriever:
    """Serve every model the exact same sources by caching each search."""

    def __init__(self, inner: Retriever) -> None:
        self._inner = inner
        self._cache: dict[tuple[str, date, int, bool, str], list[ScoredChunk]] = {}
        self._lock = asyncio.Lock()

    async def search(
        self,
        query: str,
        peildatum: date,
        k: int = 8,
        *,
        include_future: bool = False,
        mode: SearchMode = "hybrid",
    ) -> list[ScoredChunk]:
        key = (query, peildatum, k, include_future, mode)
        if key in self._cache:
            return self._cache[key]
        async with self._lock:
            if key not in self._cache:
                self._cache[key] = await self._inner.search(
                    query,
                    peildatum,
                    k,
                    include_future=include_future,
                    mode=mode,
                )
        return self._cache[key]

    async def coverage(self, peildatum: date) -> list[RegulationCoverage]:
        return await self._inner.coverage(peildatum)

    async def snapshot(self, peildatum: date) -> list[SourceDocument]:
        return await self._inner.snapshot(peildatum)

    async def articles(
        self, bwb_id: str, numbers: tuple[str, ...], peildatum: date
    ) -> list[SourceDocument]:
        return await self._inner.articles(bwb_id, numbers, peildatum)

    async def get_source(
        self, chunk_id: UUID, *, peildatum: date | None = None
    ) -> SourceDocument | None:
        return await self._inner.get_source(chunk_id, peildatum=peildatum)


@dataclass(frozen=True, slots=True)
class ModelRun:
    """One model, its measured items, and the token usage it caused."""

    model: CloudModel
    results: tuple[ItemResult, ...]
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int
    cost_usd: float | None
    label_normalizations: int = 0


class _SourceCollector:
    """Turn the pipeline's included-sources hook into stress cards."""

    def __init__(self) -> None:
        self.cards: list[SourceCard] = []

    async def __call__(self, sources: Sequence[object]) -> None:
        for included in sources:
            source = getattr(included, "source", None)
            if source is None:
                continue
            self.cards.append(
                SourceCard(
                    label=getattr(included, "label", ""),
                    chunk_id=source.chunk_id,
                    tekst=source.tekst,
                    artikel=source.metadata.artikel,
                )
            )


async def _run_model(
    model: CloudModel,
    pipeline_factory: Callable[[ContentPartsProvider], AnswerPipeline],
    provider: ContentPartsProvider,
    items: Sequence[StressItem],
) -> ModelRun:
    pipeline = pipeline_factory(provider)
    results: list[ItemResult] = []
    for item in items:
        collector = _SourceCollector()
        started = time.perf_counter()
        try:
            answer = await pipeline.answer(item.vraag, item.peildatum, on_sources=collector)
            capture = ChatCapture(sources=collector.cards, answer=answer, done=True)
            status_code = 200
        except Exception as exc:  # an error path is itself a measured outcome
            capture = ChatCapture(
                sources=collector.cards,
                error_message=f"{type(exc).__name__}: {str(exc)[:300]}",
                done=True,
            )
            status_code = 200
        latency = time.perf_counter() - started
        result = _evaluate(item, status_code, capture, latency)
        results.append(result)
        detail = ""
        if provider.last_validation_error and result.capture.answer is not None:
            notes = result.capture.answer.verifier_notes
            if any("failed validation" in note for note in notes):
                detail = f" | schema: {provider.last_validation_error[:160]}"
            provider.last_validation_error = None
        if not detail and result.capture.error_message:
            detail = f" | {result.capture.error_message[:160]}"
        elif result.hard_failure == "status-mismatch":
            detail = f" | verwacht {item.verwachte_status}"
        print(
            f"{model.label:18s} {item.id:20s} status={result.status} "
            f"failure={result.hard_failure} dekking={_percent(result.mean_support)} "
            f"{latency:.1f}s{detail}",
            flush=True,
        )
    return ModelRun(
        model=model,
        results=tuple(results),
        prompt_tokens=provider.prompt_tokens,
        completion_tokens=provider.completion_tokens,
        reasoning_tokens=provider.reasoning_tokens,
        cost_usd=provider.cost_usd(model),
        label_normalizations=provider.label_normalizations,
    )


async def run_models(
    models: Sequence[CloudModel],
    *,
    dataset: Path,
    limit: int | None,
    timeout: float,
    concurrency: int = 1,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    normalize_labels: bool = False,
) -> list[ModelRun]:
    """Run every model against the same questions and the same sources."""
    items = load_stress_dataset(dataset)
    if limit is not None:
        items = items[:limit]
    base = Settings()
    api_key = base.llm_api_key.get_secret_value() if base.llm_api_key is not None else ""
    if not api_key:
        raise RuntimeError("LLM_API_KEY ontbreekt")
    base_url = base.cloud_llm_base_url
    async with open_retriever(base) as runtime:
        retriever = ReplayingRetriever(runtime.retriever)
        async with httpx.AsyncClient(timeout=timeout) as client:
            semaphore = asyncio.Semaphore(max(1, concurrency))

            async def run_one(model: CloudModel) -> ModelRun:
                provider = ContentPartsProvider(
                    base_url=base_url,
                    model=model.model_id,
                    api_key=api_key,
                    client=client,
                    max_tokens=max_tokens,
                    normalize_labels=normalize_labels,
                )

                def factory(active: ContentPartsProvider) -> AnswerPipeline:
                    return AnswerPipeline(
                        retriever,
                        active,
                        token_counter=Utf8ByteUpperBoundCounter(),
                        abstention_tau=base.answer_abstention_tau,
                        require_quotes=True,
                    )

                async with semaphore:
                    return await _run_model(model, factory, provider, items)

            return list(await asyncio.gather(*(run_one(model) for model in models)))


def _status_matrix(runs: Sequence[ModelRun]) -> str:
    items = [result.item.id for result in runs[0].results] if runs else []
    header = "| id | " + " | ".join(run.model.label for run in runs) + " |"
    separator = "| --- |" + " --- |" * len(runs)
    lines = [header, separator]
    for position, item_id in enumerate(items):
        cells = []
        for run in runs:
            result = run.results[position]
            status = result.status or "fout"
            cells.append(f"{status}{' ⚠' if result.hard_failure else ''}")
        lines.append(f"| {item_id} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _compare_markdown(runs: Sequence[ModelRun]) -> str:
    summary_lines = [
        "| model | harde fouten | weggehaald | omlaag | dekking gem. | dekking min. | "
        "latentie gem. | prompttok. | outputtok. | reasoningtok. | kosten |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for run in runs:
        aggregate = _aggregate(list(run.results))
        cost = "-" if run.cost_usd is None else f"${run.cost_usd:.4f}"
        summary_lines.append(
            f"| {run.model.label} | {aggregate['hard_failures']} | {aggregate['claims_removed']} | "
            f"{aggregate['status_downgraded']} | {_percent(aggregate['mean_support_ratio'])} | "
            f"{_percent(aggregate['min_support_ratio'])} | "
            f"{aggregate['mean_latency_seconds']:.1f}s | {run.prompt_tokens} | "
            f"{run.completion_tokens} | {run.reasoning_tokens} | {cost} |"
        )
    lines = [
        "# Chinese modellen op de antwoord-stresstest",
        "",
        "Elke rij is één model op dezelfde 22 vragen, met per vraag dezelfde bronnen",
        "uit dezelfde retrieval. Gemeten via de echte `AnswerPipeline` (prompt,",
        "schema, citatieverifier). De transportlaag is lokaal: deze modellen geven",
        "`content` als lijst met `thinking`- en `text`-onderdelen, en de productadapter",
        "leest alleen strings.",
        "",
        "## Samenvatting",
        "",
        *summary_lines,
        "",
        "## Status per vraag",
        "",
        "⚠ = harde fout (statusmismatch, foutpad, schema, niet-Nederlands).",
        "",
        _status_matrix(runs),
        "",
        "## Per model",
        "",
    ]
    for run in runs:
        aggregate = _aggregate(list(run.results))
        lines.extend(
            [
                f"### {run.model.label} (`{run.model.model_id}`)",
                "",
                f"- prijs: ${run.model.input_usd_per_million}/M in, "
                f"${run.model.output_usd_per_million}/M uit"
                + (f" — {run.model.note}" if run.model.note else ""),
                f"- statussen: {aggregate['statuses']}",
                f"- schema ongeldig: {aggregate['schema_invalid']}",
                f"- bron_ids hersteld: {run.label_normalizations}",
                f"- foutpad: {aggregate['error_events']}",
                "- punten met een getal buiten de bron: "
                f"{aggregate['points_with_unsupported_numbers']}",
                f"- punten met een artikelnummer buiten de bron: "
                f"{aggregate['points_with_article_mismatch']}",
                "",
                "| id | verwacht | status | fout | dekking | s |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for result in run.results:
            lines.append(
                f"| {result.item.id} | {result.item.verwachte_status or '-'} | "
                f"{result.status or '-'} | {result.hard_failure or '-'} | "
                f"{_percent(result.mean_support)} | {result.latency_seconds:.1f} |"
            )
        lines.append("")
        for result in run.results:
            if result.capture.answer is not None:
                answer = result.capture.answer
                lines.extend(
                    [
                        f"**{result.item.id}** — {answer.status}: {answer.samenvatting}",
                        "",
                    ]
                )
            elif result.capture.error_message:
                lines.extend([f"**{result.item.id}** — fout: {result.capture.error_message}", ""])
    return "\n".join(lines)


def _compare_json(runs: Sequence[ModelRun]) -> str:
    return (
        json.dumps(
            {
                "models": [
                    {
                        "model_id": run.model.model_id,
                        "label": run.model.label,
                        "pricing": {
                            "input_usd_per_million": run.model.input_usd_per_million,
                            "output_usd_per_million": run.model.output_usd_per_million,
                        },
                        "usage": {
                            "prompt_tokens": run.prompt_tokens,
                            "completion_tokens": run.completion_tokens,
                            "reasoning_tokens": run.reasoning_tokens,
                            "cost_usd": run.cost_usd,
                        },
                        "aggregate": _aggregate(list(run.results)),
                        "items": [
                            {
                                "id": result.item.id,
                                "vraag": result.item.vraag,
                                "verwachte_status": result.item.verwachte_status,
                                "status": result.status,
                                "hard_failure": result.hard_failure,
                                "latency_seconds": round(result.latency_seconds, 3),
                                "support_ratios": [round(r, 3) for r in result.support_ratios],
                                "article_mismatches": list(result.article_mismatches),
                                "unsupported_numbers": list(result.unsupported_numbers),
                                "claims_removed": result.claims_removed,
                                "status_downgraded": result.status_downgraded,
                                "answer": (
                                    result.capture.answer.model_dump(mode="json")
                                    if result.capture.answer is not None
                                    else None
                                ),
                                "error_message": result.capture.error_message,
                            }
                            for result in run.results
                        ],
                    }
                    for run in runs
                ]
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )


def main(argv: list[str] | None = None) -> int:
    """Run the stress set per cloud model and write one comparison pair."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--md-out", type=Path, default=None)
    parser.add_argument(
        "--models",
        default=",".join(model.model_id for model in CHINESE_MODELS),
        help="komma-lijst met model-id's; standaard alle Chinese modellen",
    )
    parser.add_argument(
        "--include-reference",
        action="store_true",
        help="voeg ministral-3b en mistral-medium toe als referentie",
    )
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    parser.add_argument(
        "--normalize-labels",
        action="store_true",
        help="herstel bron_ids als '3' naar '[3]' voordat het schema valideert",
    )
    args = parser.parse_args(argv)

    wanted = [entry.strip() for entry in args.models.split(",") if entry.strip()]
    known = {model.model_id: model for model in (*CHINESE_MODELS, *REFERENCE_MODELS)}
    unknown = [entry for entry in wanted if entry not in known]
    if unknown:
        raise SystemExit(f"onbekend model in --models: {', '.join(unknown)}")
    models = [known[entry] for entry in wanted]
    if args.include_reference:
        chosen = {model.model_id for model in models}
        models.extend(model for model in REFERENCE_MODELS if model.model_id not in chosen)

    runs = asyncio.run(
        run_models(
            models,
            dataset=args.dataset,
            limit=args.limit,
            timeout=args.timeout,
            concurrency=args.concurrency,
            max_tokens=args.max_tokens,
            normalize_labels=args.normalize_labels,
        )
    )
    json_out = args.json_out or args.report_dir / "answer-stress-chinese-models.json"
    md_out = args.md_out or args.report_dir / "answer-stress-chinese-models.md"
    json_out.parent.mkdir(parents=True, exist_ok=True)
    md_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(_compare_json(runs), encoding="utf-8")
    md_out.write_text(_compare_markdown(runs), encoding="utf-8")
    for run in runs:
        aggregate = _aggregate(list(run.results))
        print(
            f"{run.model.label:18s} hard={aggregate['hard_failures']} "
            f"dekking={_percent(aggregate['mean_support_ratio'])} "
            f"statussen={aggregate['statuses']} kosten={run.cost_usd}"
        )
    print(f"rapport: {md_out} en {json_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
