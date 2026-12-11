/**
 * API-types van Kamerchat.
 *
 * Deze file is de enige plek waar het contract met de FastAPI-backend staat.
 * Houd hem in sync met `apps/api/src/kamerchat/api/schemas/`; wijkt de server af,
 * dan faalt de runtime-validatie in `$lib/api/client.ts` met een leesbare melding.
 */

/** Rol van een bericht in de gesprekshistorie. */
export type ChatRole = 'user' | 'assistant';

/** Uitkomst van de answer-pipeline. */
export type AnswerStatus = 'beantwoord' | 'onzeker' | 'buiten_scope';

/** Feedbackscore: -1 is duim omlaag, 1 is duim omhoog. */
export type FeedbackScore = -1 | 1;

/** Eén bericht zoals het naar `POST /api/chat` gaat. */
export interface ChatTurn {
	role: ChatRole;
	content: string;
}

/** Filters die de zoekruimte beperken. Weglaten of `undefined` = geen filter. */
export interface Filters {
	van?: string;
	tot?: string;
	fractie?: string;
	spreker?: string;
}

/** Body van `POST /api/chat`. */
export interface ChatRequest {
	messages: ChatTurn[];
	filters: Filters;
}

/** Metadata van een chunk, zoals de ingest hem heeft vastgelegd. */
export interface SourceMetadata {
	vergadering_titel: string;
	datum: string;
	vergadering_soort: string;
	publicatiestatus: string;
	spreker_naam: string;
	spreker_fractie: string;
	spreker_functie: string;
	tijd_begin: string;
	agendapunt_titel: string;
	agendapunt_onderwerp: string;
	bron_url: string;
}

/** Eén bronfragment waar een antwoord naar verwijst. */
export interface Source {
	chunk_id: string;
	tekst: string;
	metadata: SourceMetadata;
}

/** Bewering in een antwoord, met de bronnen die hem onderbouwen. */
export interface AnswerPoint {
	tekst: string;
	bron_ids: string[];
}

/** Letterlijk citaat uit een chunk. */
export interface Citation {
	bron_id: string;
	quote: string;
}

/** Volledig antwoord van `POST /api/chat`. */
export interface VerifiedAnswer {
	status: AnswerStatus;
	samenvatting: string;
	punten: AnswerPoint[];
	citaten: Citation[];
	voorbehouden: string[];
	vervolgvragen: string[];
	bronnen: Source[];
	verifier_notes: string[];
}

/** Body van `POST /api/feedback`. */
export interface FeedbackRequest {
	vraag: string;
	antwoord: string;
	chunk_ids: string[];
	score: FeedbackScore;
	opmerking?: string;
}

/** Eén resultaat van `GET /api/search`. */
export interface SearchResult {
	chunk_id: string;
	tekst: string;
	score: number;
	metadata: SourceMetadata;
}

/** Respons van `GET /api/search`. */
export interface SearchResponse {
	results: SearchResult[];
}

/** Eén suggestie van `GET /api/sprekers`. */
export interface SpeakerSuggestion {
	naam: string;
	fractie: string;
	aantal: number;
}

/** Respons van `GET /api/sprekers`. */
export interface SpeakersResponse {
	sprekers: SpeakerSuggestion[];
}

/** Respons van `GET /api/stats`. */
export interface StatsResponse {
	vergaderingen: number;
	chunks: number;
	sprekers: number;
	van: string | null;
	tot: string | null;
	geembed: number;
}

/** Status van één onderdeel in `GET /api/health`. */
export interface HealthComponent {
	ok: boolean;
	detail: string;
}

/** Respons van `GET /api/health`. */
export interface HealthResponse {
	status: 'ok' | 'degraded';
	version: string;
	database: HealthComponent;
	embeddings: HealthComponent;
	llm: HealthComponent;
}
