/**
 * Getypeerde client voor de Kamerchat-API.
 *
 * Alles wat met HTTP te maken heeft staat hier: de basis-URL, time-outs,
 * foutvertaling en de runtime-controle op wat de server teruggeeft. Componenten
 * en stores praten alleen met de functies onderaan deze file.
 */

import { env } from '$env/dynamic/public';

import type {
	AnswerPoint,
	ChatRequest,
	Citation,
	FeedbackRequest,
	Filters,
	HealthComponent,
	HealthResponse,
	SearchResponse,
	SearchResult,
	Source,
	SourceMetadata,
	SpeakerSuggestion,
	SpeakersResponse,
	StatsResponse,
	VerifiedAnswer
} from '../types';

/** Adres van de lokale API; overschrijfbaar met de omgevingsvariabele PUBLIC_API_BASE. */
const DEFAULT_API_BASE = 'http://127.0.0.1:8000';

/** Time-out voor gewone leesverzoeken. */
const REQUEST_TIMEOUT_MS = 15_000;

/** Time-out voor een chatvraag: retrieval plus LLM duurt langer. */
const CHAT_TIMEOUT_MS = 90_000;

/** Time-out voor de healthcheck; die mag nooit de UI ophouden. */
const HEALTH_TIMEOUT_MS = 5_000;

/** Basis-URL zonder afsluitende slash. */
const portfolioBase = import.meta.env.VITE_KAMERCHAT_API_BASE;
export const demo = portfolioBase === 'demo';
export const API_BASE: string = zonderAfsluitendeSlash(
	portfolioBase || (env.PUBLIC_API_BASE ?? '').trim() || DEFAULT_API_BASE
);

/** Soort fout, zodat de UI kan beslissen of opnieuw proberen zin heeft. */
export type ApiErrorKind = 'netwerk' | 'timeout' | 'status' | 'onverwacht';

/** Fout uit de API-laag, altijd met een Nederlandse melding die de UI kan tonen. */
export class ApiError extends Error {
	readonly kind: ApiErrorKind;
	readonly status: number | null;

	constructor(kind: ApiErrorKind, message: string, status: number | null = null) {
		super(message);
		this.name = 'ApiError';
		this.kind = kind;
		this.status = status;
	}
}

/** Queryparameters van `GET /api/search`. */
export interface SearchParams {
	q: string;
	van?: string;
	tot?: string;
	fractie?: string;
	spreker?: string;
	k?: number;
}

/** Is dit een afgebroken verzoek (door de gebruiker, niet door een time-out)? */
export function isAfgebroken(error: unknown): boolean {
	return error instanceof Error && error.name === 'AbortError';
}

/** Zet een onbekende fout om in een regel die je aan de gebruiker kunt tonen. */
export function beschrijfFout(error: unknown): string {
	if (error instanceof ApiError) return error.message;
	if (isAfgebroken(error)) return 'De aanvraag is afgebroken.';
	return 'Er ging iets onverwachts mis. Probeer het opnieuw.';
}

function zonderAfsluitendeSlash(waarde: string): string {
	return waarde.replace(/\/+$/, '');
}

interface RequestOptions {
	method?: 'GET' | 'POST';
	body?: unknown;
	signal?: AbortSignal;
	timeoutMs?: number;
}

/** Doe één verzoek en geef de ruwe JSON terug; validatie gebeurt per endpoint. */
async function requestJson(path: string, options: RequestOptions = {}): Promise<unknown> {
	const { method = 'GET', body, signal, timeoutMs = REQUEST_TIMEOUT_MS } = options;

	if (signal?.aborted === true) {
		throw new DOMException('Aanvraag afgebroken', 'AbortError');
	}

	const controller = new AbortController();
	let tijdVerstreken = false;
	const breekAf = (): void => controller.abort();
	signal?.addEventListener('abort', breekAf, { once: true });
	const timer = setTimeout(() => {
		tijdVerstreken = true;
		controller.abort();
	}, timeoutMs);

	try {
		const headers: Record<string, string> = { Accept: 'application/json' };
		if (body !== undefined) headers['Content-Type'] = 'application/json';

		const antwoord = await fetch(`${API_BASE}${path}`, {
			method,
			headers,
			body: body === undefined ? undefined : JSON.stringify(body),
			signal: controller.signal
		});

		if (!antwoord.ok) {
			throw new ApiError('status', await leesFoutmelding(antwoord), antwoord.status);
		}

		if (antwoord.status === 204) return null;

		const tekst = await antwoord.text();
		if (tekst.trim() === '') return null;

		try {
			return JSON.parse(tekst) as unknown;
		} catch {
			throw new ApiError('onverwacht', 'De API gaf geen leesbare JSON terug.');
		}
	} catch (error) {
		if (error instanceof ApiError) throw error;
		if (isAfgebroken(error)) {
			if (tijdVerstreken) {
				throw new ApiError('timeout', 'De API reageerde niet op tijd. Probeer het opnieuw.');
			}
			throw error;
		}
		throw new ApiError(
			'netwerk',
			`De API is niet bereikbaar op ${API_BASE}. Controleer of de server draait en probeer het opnieuw.`
		);
	} finally {
		clearTimeout(timer);
		signal?.removeEventListener('abort', breekAf);
	}
}

/** Haal de `detail` uit een foutrespons, met een neutrale terugvaltekst. */
async function leesFoutmelding(antwoord: Response): Promise<string> {
	const terugval =
		antwoord.status === 503
			? 'De zoekfunctie is tijdelijk niet beschikbaar (503). Probeer het later opnieuw.'
			: antwoord.status === 422
				? 'De vraag of de filters zijn niet geldig (422). Pas je invoer aan.'
				: `De API gaf een foutmelding (${antwoord.status}).`;

	try {
		const data: unknown = await antwoord.json();
		if (isRecord(data) && typeof data.detail === 'string' && data.detail.trim() !== '') {
			return data.detail;
		}
	} catch {
		// Geen JSON-body; de terugvaltekst is dan het beste dat we hebben.
	}
	return terugval;
}

function normaliseerFilters(filters: Filters): Filters {
	const schoon: Filters = {};
	const velden = ['van', 'tot', 'fractie', 'spreker'] as const;
	for (const veld of velden) {
		const waarde = filters[veld]?.trim();
		if (waarde !== undefined && waarde !== '') schoon[veld] = waarde;
	}
	return schoon;
}

/* ------------------------------------------------------------------ */
/* Runtime-controle en normalisatie van serverdata                     */
/* ------------------------------------------------------------------ */

function isRecord(waarde: unknown): waarde is Record<string, unknown> {
	return typeof waarde === 'object' && waarde !== null && !Array.isArray(waarde);
}

function isString(waarde: unknown): waarde is string {
	return typeof waarde === 'string';
}

function lijst(waarde: unknown): unknown[] {
	return Array.isArray(waarde) ? waarde : [];
}

function tekst(waarde: unknown): string {
	return typeof waarde === 'string' ? waarde : '';
}

function getal(waarde: unknown): number {
	return typeof waarde === 'number' && Number.isFinite(waarde) ? waarde : 0;
}

function tekstLijst(waarde: unknown): string[] {
	return lijst(waarde).filter(isString);
}

function mapDefined<T>(waarden: unknown[], maak: (waarde: unknown) => T | null): T[] {
	const resultaat: T[] = [];
	for (const waarde of waarden) {
		const item = maak(waarde);
		if (item !== null) resultaat.push(item);
	}
	return resultaat;
}

function normaliseerMetadata(waarde: unknown): SourceMetadata | null {
	if (!isRecord(waarde)) return null;
	return {
		vergadering_titel: tekst(waarde.vergadering_titel),
		datum: tekst(waarde.datum),
		vergadering_soort: tekst(waarde.vergadering_soort),
		publicatiestatus: tekst(waarde.publicatiestatus),
		spreker_naam: tekst(waarde.spreker_naam),
		spreker_fractie: tekst(waarde.spreker_fractie),
		spreker_functie: tekst(waarde.spreker_functie),
		tijd_begin: tekst(waarde.tijd_begin),
		agendapunt_titel: tekst(waarde.agendapunt_titel),
		agendapunt_onderwerp: tekst(waarde.agendapunt_onderwerp),
		bron_url: tekst(waarde.bron_url)
	};
}

function normaliseerBron(waarde: unknown): Source | null {
	if (!isRecord(waarde) || !isString(waarde.chunk_id)) return null;
	const metadata = normaliseerMetadata(waarde.metadata);
	if (metadata === null) return null;
	return { chunk_id: waarde.chunk_id, tekst: tekst(waarde.tekst), metadata };
}

function normaliseerPunt(waarde: unknown): AnswerPoint | null {
	if (!isRecord(waarde) || !isString(waarde.tekst)) return null;
	return { tekst: waarde.tekst, bron_ids: tekstLijst(waarde.bron_ids) };
}

function normaliseerCitaat(waarde: unknown): Citation | null {
	if (!isRecord(waarde) || !isString(waarde.bron_id) || !isString(waarde.quote)) return null;
	return { bron_id: waarde.bron_id, quote: waarde.quote };
}

/**
 * Controleer en normaliseer een antwoord.
 *
 * Wordt gebruikt voor het chatantwoord én voor antwoorden die eerder in
 * `localStorage` zijn opgeslagen, zodat oude of beschadigde data de UI niet sloopt.
 */
export function normaliseerAntwoord(waarde: unknown): VerifiedAnswer | null {
	if (!isRecord(waarde)) return null;
	const { status } = waarde;
	if (status !== 'beantwoord' && status !== 'onzeker' && status !== 'buiten_scope') return null;
	if (!isString(waarde.samenvatting)) return null;

	return {
		status,
		samenvatting: waarde.samenvatting,
		punten: mapDefined(lijst(waarde.punten), normaliseerPunt),
		citaten: mapDefined(lijst(waarde.citaten), normaliseerCitaat),
		voorbehouden: tekstLijst(waarde.voorbehouden),
		vervolgvragen: tekstLijst(waarde.vervolgvragen),
		bronnen: mapDefined(lijst(waarde.bronnen), normaliseerBron),
		verifier_notes: tekstLijst(waarde.verifier_notes)
	};
}

function normaliseerZoekresultaat(waarde: unknown): SearchResult | null {
	if (!isRecord(waarde) || !isString(waarde.chunk_id)) return null;
	const metadata = normaliseerMetadata(waarde.metadata);
	if (metadata === null) return null;
	return {
		chunk_id: waarde.chunk_id,
		tekst: tekst(waarde.tekst),
		score: getal(waarde.score),
		metadata
	};
}

function normaliseerSpreker(waarde: unknown): SpeakerSuggestion | null {
	if (!isRecord(waarde) || !isString(waarde.naam)) return null;
	return {
		naam: waarde.naam,
		fractie: tekst(waarde.fractie),
		aantal: getal(waarde.aantal)
	};
}

function normaliseerHealthComponent(waarde: unknown): HealthComponent {
	if (!isRecord(waarde)) return { ok: false, detail: 'onbekend' };
	return { ok: waarde.ok === true, detail: tekst(waarde.detail) || 'onbekend' };
}

function normaliseerHealth(waarde: unknown): HealthResponse | null {
	if (!isRecord(waarde)) return null;
	const database = normaliseerHealthComponent(waarde.database);
	const embeddings = normaliseerHealthComponent(waarde.embeddings);
	const llm = normaliseerHealthComponent(waarde.llm);
	const allesOk = waarde.status === 'ok' && database.ok && embeddings.ok && llm.ok;
	return {
		status: allesOk ? 'ok' : 'degraded',
		version: tekst(waarde.version),
		database,
		embeddings,
		llm
	};
}

/* ------------------------------------------------------------------ */
/* Endpoints                                                           */
/* ------------------------------------------------------------------ */

/**
 * Stel een vraag aan de API.
 *
 * De historie gaat mee zodat de server vervolgvragen kan interpreteren; lege
 * filters worden weggelaten zodat de server ze als "geen filter" leest.
 */
export async function chat(request: ChatRequest, signal?: AbortSignal): Promise<VerifiedAnswer> {
	if (demo) {
		const { extracts } = await import('./demo');
		signal?.throwIfAborted();
		return extracts(request);
	}
	const data = await requestJson('/api/chat', {
		method: 'POST',
		body: { messages: request.messages, filters: normaliseerFilters(request.filters) },
		signal,
		timeoutMs: CHAT_TIMEOUT_MS
	});
	const antwoord = normaliseerAntwoord(data);
	if (antwoord === null) {
		throw new ApiError('onverwacht', 'Het antwoord van de API had een onverwachte vorm.');
	}
	return antwoord;
}

/** Zoek rechtstreeks in de chunks (voor het bronnenpaneel en voor debuggen). */
export async function zoek(params: SearchParams, signal?: AbortSignal): Promise<SearchResponse> {
	const query = new URLSearchParams();
	query.set('q', params.q);
	if (params.van !== undefined && params.van !== '') query.set('van', params.van);
	if (params.tot !== undefined && params.tot !== '') query.set('tot', params.tot);
	if (params.fractie !== undefined && params.fractie !== '') query.set('fractie', params.fractie);
	if (params.spreker !== undefined && params.spreker !== '') query.set('spreker', params.spreker);
	if (params.k !== undefined) query.set('k', String(params.k));

	const data = await requestJson(`/api/search?${query.toString()}`, { signal });
	if (!isRecord(data)) {
		throw new ApiError('onverwacht', 'De zoekresultaten van de API hadden een onverwachte vorm.');
	}
	return { results: mapDefined(lijst(data.results), normaliseerZoekresultaat) };
}

/** Naamautocomplete voor het sprekerfilter. */
export async function zoekSprekers(q: string, signal?: AbortSignal): Promise<SpeakersResponse> {
	if (demo) {
		const { speakers } = await import('./demo');
		signal?.throwIfAborted();
		return speakers(q);
	}
	const query = new URLSearchParams();
	if (q.trim() !== '') query.set('q', q.trim());
	const data = await requestJson(`/api/sprekers?${query.toString()}`, { signal });
	if (!isRecord(data)) {
		throw new ApiError('onverwacht', 'De sprekerslijst van de API had een onverwachte vorm.');
	}
	return { sprekers: mapDefined(lijst(data.sprekers), normaliseerSpreker) };
}

/** Cijfers over de index, voor de footer. */
export async function haalStats(signal?: AbortSignal): Promise<StatsResponse> {
	const data = await requestJson('/api/stats', { signal });
	if (!isRecord(data)) {
		throw new ApiError('onverwacht', 'De statistieken van de API hadden een onverwachte vorm.');
	}
	return {
		vergaderingen: getal(data.vergaderingen),
		chunks: getal(data.chunks),
		sprekers: getal(data.sprekers),
		van: isString(data.van) ? data.van : null,
		tot: isString(data.tot) ? data.tot : null,
		geembed: getal(data.geembed)
	};
}

/** Gezondheid van database, embeddings en LLM. */
export async function haalHealth(signal?: AbortSignal): Promise<HealthResponse> {
	const data = await requestJson('/api/health', { signal, timeoutMs: HEALTH_TIMEOUT_MS });
	const health = normaliseerHealth(data);
	if (health === null) {
		throw new ApiError('onverwacht', 'De healthcheck van de API had een onverwachte vorm.');
	}
	return health;
}

/**
 * Stuur een duim omhoog of omlaag.
 *
 * De server antwoordt met 204; er is dus geen body om te controleren.
 */
export async function stuurFeedback(request: FeedbackRequest): Promise<void> {
	if (demo) return; // Local conversation rating only.
	await requestJson('/api/feedback', {
		method: 'POST',
		body: {
			vraag: request.vraag,
			antwoord: request.antwoord,
			chunk_ids: request.chunk_ids,
			score: request.score,
			...(request.opmerking === undefined ? {} : { opmerking: request.opmerking })
		}
	});
}
