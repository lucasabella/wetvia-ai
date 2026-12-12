/**
 * Chatstate van Kamerchat, opgebouwd met runes (Svelte 5).
 *
 * De store is de enige plek met gesprekslogica: hij kent de berichten, de filters,
 * de lopende aanvraag, de fout en de selectie in het bronnenpaneel. Gesprekken
 * worden in `localStorage` bewaard zodat een herlaadbeurt niets kwijtraakt.
 *
 * De store is bewust een class en geen singleton: `+page.svelte` maakt er één per
 * pagina, waardoor server-rendering geen state tussen verzoeken kan delen.
 */

import { browser } from '$app/environment';
import {
	demo,
	beschrijfFout,
	chat,
	isAfgebroken,
	normaliseerAntwoord,
	stuurFeedback
} from '../api/client';
import { titelVanVraag } from '../format';
import { leesOpslag, schrijfOpslag } from '../storage';
import type { ChatTurn, FeedbackScore, Filters, VerifiedAnswer } from '../types';

/** Opslagsleutel; het versienummer maakt een toekomstige migratie mogelijk. */
const OPSLAG_SLEUTEL = demo ? 'kamerchat.demo.v1' : 'kamerchat.gesprekken.v1';
const OPSLAG_VERSIE = 1;

/** Bewaar hooguit dit aantal gesprekken. */
const MAX_GESPREKKEN = 25;

/** En hooguit ongeveer zoveel tekens, zodat localStorage niet volloopt. */
const MAX_OPSLAG_TEKENS = 1_500_000;

/** Eén vraag van de gebruiker. */
export interface UserTurn {
	id: string;
	role: 'user';
	content: string;
}

/** Eén antwoord, inclusief de vraag waarop het antwoord kwam (voor feedback). */
export interface AnswerTurn {
	id: string;
	role: 'assistant';
	vraag: string;
	answer: VerifiedAnswer;
	score: FeedbackScore | null;
}

/** Bericht in de chat. */
export type Turn = UserTurn | AnswerTurn;

/** Eén opgeslagen gesprek. */
export interface Gesprek {
	id: string;
	titel: string;
	bijgewerkt: string;
	turns: Turn[];
	filters: Filters;
}

let teller = 0;

/** Uniek genoeg id voor UI-doeleinden; geen server-identiteit. */
function maakId(prefix: string): string {
	teller += 1;
	return `${prefix}-${Date.now().toString(36)}-${teller.toString(36)}`;
}

function isRecord(waarde: unknown): waarde is Record<string, unknown> {
	return typeof waarde === 'object' && waarde !== null && !Array.isArray(waarde);
}

function leesFilters(waarde: unknown): Filters {
	const filters: Filters = {};
	if (!isRecord(waarde)) return filters;
	const velden = ['van', 'tot', 'fractie', 'spreker'] as const;
	for (const veld of velden) {
		const inhoud = waarde[veld];
		if (typeof inhoud === 'string' && inhoud !== '') filters[veld] = inhoud;
	}
	return filters;
}

function leesTurn(waarde: unknown): Turn | null {
	if (!isRecord(waarde) || typeof waarde.id !== 'string') return null;

	if (waarde.role === 'user') {
		return typeof waarde.content === 'string'
			? { id: waarde.id, role: 'user', content: waarde.content }
			: null;
	}

	if (waarde.role === 'assistant') {
		const answer = normaliseerAntwoord(waarde.answer);
		if (answer === null) return null;
		const score = waarde.score === 1 || waarde.score === -1 ? waarde.score : null;
		return {
			id: waarde.id,
			role: 'assistant',
			vraag: typeof waarde.vraag === 'string' ? waarde.vraag : '',
			answer,
			score
		};
	}

	return null;
}

function leesGesprek(waarde: unknown): Gesprek | null {
	if (!isRecord(waarde) || typeof waarde.id !== 'string') return null;
	if (!Array.isArray(waarde.turns)) return null;

	const turns: Turn[] = [];
	for (const item of waarde.turns) {
		const turn = leesTurn(item);
		if (turn !== null) turns.push(turn);
	}
	if (turns.length === 0) return null;

	return {
		id: waarde.id,
		titel: typeof waarde.titel === 'string' && waarde.titel !== '' ? waarde.titel : 'Zonder titel',
		bijgewerkt: typeof waarde.bijgewerkt === 'string' ? waarde.bijgewerkt : '',
		turns,
		filters: leesFilters(waarde.filters)
	};
}

/** Leest de opgeslagen JSON; onbekende of beschadigde gesprekken vallen af. */
function leesOpgeslagenGesprekken(ruw: string): Gesprek[] {
	let data: unknown;
	try {
		data = JSON.parse(ruw);
	} catch {
		return [];
	}
	if (!isRecord(data) || !Array.isArray(data.gesprekken)) return [];

	const gesprekken: Gesprek[] = [];
	for (const item of data.gesprekken) {
		const gesprek = leesGesprek(item);
		if (gesprek !== null) gesprekken.push(gesprek);
	}
	return gesprekken;
}

function eersteVraagUit(turns: Turn[]): string | null {
	for (const turn of turns) {
		if (turn.role === 'user') return turn.content;
	}
	return null;
}

function laatsteVraagUit(turns: Turn[]): string | null {
	for (let index = turns.length - 1; index >= 0; index -= 1) {
		const turn = turns[index];
		if (turn !== undefined && turn.role === 'user') return turn.content;
	}
	return null;
}

function laatsteAntwoordUit(turns: Turn[]): AnswerTurn | null {
	for (let index = turns.length - 1; index >= 0; index -= 1) {
		const turn = turns[index];
		if (turn !== undefined && turn.role === 'assistant') return turn;
	}
	return null;
}

/** Chatstate plus gesprekkenhistorie. */
export class ChatStore {
	turns = $state<Turn[]>([]);
	filters = $state<Filters>({});
	gesprekken = $state<Gesprek[]>([]);
	actiefGesprekId = $state('');
	lopend = $state(false);
	fout = $state<string | null>(null);
	actiefAntwoordId = $state<string | null>(null);
	actieveBronId = $state<string | null>(null);
	/** Alleen op mobiel: is het bronnenpaneel uitgeklapt? */
	bronnenOpen = $state(false);

	#controller: AbortController | null = null;
	#laatsteVraag: string | null = null;
	#geinitialiseerd = false;

	/** Het antwoord waarvan de bronnen nu in het rechterpaneel staan. */
	get actiefAntwoord(): AnswerTurn | null {
		if (this.actiefAntwoordId !== null) {
			const gekozen = this.turns.find(
				(turn): turn is AnswerTurn => turn.role === 'assistant' && turn.id === this.actiefAntwoordId
			);
			if (gekozen !== undefined) return gekozen;
		}
		return laatsteAntwoordUit(this.turns);
	}

	/** Zijn er filters ingesteld? */
	get heeftFilters(): boolean {
		return Object.keys(this.filters).length > 0;
	}

	/** Liggen de datums in de juiste volgorde? Zo niet, dan sturen we niets. */
	get filtersGeldig(): boolean {
		const { van, tot } = this.filters;
		if (van === undefined || tot === undefined) return true;
		if (van === '' || tot === '') return true;
		return van <= tot;
	}

	/** Laad de bewaarde gesprekken; alleen in de browser. */
	initialiseer(): void {
		if (!browser || this.#geinitialiseerd) return;
		this.#geinitialiseerd = true;

		const ruw = leesOpslag(OPSLAG_SLEUTEL);
		this.gesprekken = ruw === null ? [] : leesOpgeslagenGesprekken(ruw);

		const eerste = this.gesprekken[0];
		if (eerste !== undefined) {
			this.#openGesprek(eerste);
		} else {
			this.actiefGesprekId = maakId('gesprek');
		}
	}

	/** Begin een leeg gesprek; het oude gesprek wordt eerst bewaard. */
	nieuwGesprek(): void {
		this.#bewaarHuidige();
		this.#controller?.abort();
		this.#controller = null;
		this.lopend = false;
		this.turns = [];
		this.filters = {};
		this.fout = null;
		this.actiefGesprekId = maakId('gesprek');
		this.actiefAntwoordId = null;
		this.actieveBronId = null;
		this.bronnenOpen = false;
		this.#laatsteVraag = null;
	}

	/** Open een bewaard gesprek. */
	kiesGesprek(id: string): void {
		if (id === this.actiefGesprekId) return;
		this.#bewaarHuidige();
		const gesprek = this.gesprekken.find((item) => item.id === id);
		if (gesprek === undefined) return;
		this.#openGesprek(gesprek);
	}

	/** Verwijder een gesprek uit de lijst en uit localStorage. */
	verwijderGesprek(id: string): void {
		this.gesprekken = this.gesprekken.filter((item) => item.id !== id);
		this.#schrijfOpslag();
		if (id !== this.actiefGesprekId) return;

		const volgende = this.gesprekken[0];
		if (volgende !== undefined) {
			this.#openGesprek(volgende);
		} else {
			this.nieuwGesprek();
		}
	}

	/** Zet één filter; een lege waarde haalt het filter weg. */
	zetFilter(veld: keyof Filters, waarde: string): void {
		const volgende: Filters = { ...this.filters };
		if (waarde.trim() === '') {
			delete volgende[veld];
		} else {
			volgende[veld] = waarde;
		}
		this.filters = volgende;
		this.#bewaarHuidige();
	}

	/** Haal alle filters weg. */
	wisFilters(): void {
		this.filters = {};
		this.#bewaarHuidige();
	}

	/** Stel een vraag en wacht het geverifieerde antwoord af. */
	async vraagStellen(tekst: string): Promise<void> {
		const vraag = tekst.trim();
		if (vraag === '' || this.lopend) return;
		if (!this.filtersGeldig) {
			this.fout = 'De begindatum van het filter ligt na de einddatum. Pas de periode aan.';
			return;
		}

		this.turns = [...this.turns, { id: maakId('vraag'), role: 'user', content: vraag }];
		this.#laatsteVraag = vraag;
		await this.#verstuur(vraag);
	}

	/** Probeer de laatste vraag opnieuw na een fout, zonder hem te dupliceren. */
	async opnieuwProberen(): Promise<void> {
		if (this.lopend) return;
		const vraag = this.#laatsteVraag ?? laatsteVraagUit(this.turns);
		if (vraag === null || vraag.trim() === '') return;
		await this.#verstuur(vraag);
	}

	/** Duim omhoog of omlaag; fouten worden bewust genegeerd. */
	async geefFeedback(turnId: string, score: FeedbackScore): Promise<void> {
		const turn = this.turns.find(
			(item): item is AnswerTurn => item.role === 'assistant' && item.id === turnId
		);
		if (turn === undefined || turn.score === score) return;

		this.turns = this.turns.map((item) =>
			item.id === turnId && item.role === 'assistant' ? { ...item, score } : item
		);
		this.#bewaarHuidige();

		try {
			await stuurFeedback({
				vraag: turn.vraag,
				antwoord: turn.answer.samenvatting,
				chunk_ids: turn.answer.bronnen.map((bron) => bron.chunk_id),
				score
			});
		} catch {
			// Feedback is bijzaak: een netwerkfout mag de chat nooit blokkeren.
		}
	}

	/** Open een bron in het paneel; de bronkaart scrolt zichzelf in beeld. */
	openBron(answerId: string, bronId: string): void {
		this.actiefAntwoordId = answerId;
		this.actieveBronId = bronId;
		this.bronnenOpen = true;
	}

	/** Toon alle bronnen van een antwoord, zonder een specifieke bron te kiezen. */
	toonBronnen(answerId: string): void {
		this.actiefAntwoordId = answerId;
		this.actieveBronId = null;
		this.bronnenOpen = true;
	}

	/** Klap het bronnenpaneel open of dicht (mobiel). */
	zetBronnenOpen(open: boolean): void {
		this.bronnenOpen = open;
	}

	/** Breek een lopende aanvraag af; bij het verlaten van de pagina. */
	stop(): void {
		this.#controller?.abort();
		this.#controller = null;
		this.lopend = false;
	}

	#openGesprek(gesprek: Gesprek): void {
		this.#controller?.abort();
		this.#controller = null;
		this.lopend = false;
		this.fout = null;
		this.actiefGesprekId = gesprek.id;
		this.turns = gesprek.turns;
		this.filters = { ...gesprek.filters };
		this.actiefAntwoordId = laatsteAntwoordUit(gesprek.turns)?.id ?? null;
		this.actieveBronId = null;
		this.bronnenOpen = false;
		this.#laatsteVraag = laatsteVraagUit(gesprek.turns);
	}

	/** Historie zoals de API hem verwacht: alleen rol en tekst. */
	#historie(): ChatTurn[] {
		return this.turns.map((turn) => {
			if (turn.role === 'user') return { role: 'user', content: turn.content };
			const punten = turn.answer.punten.map((punt) => `- ${punt.tekst}`).join('\n');
			return {
				role: 'assistant',
				content: punten === '' ? turn.answer.samenvatting : `${turn.answer.samenvatting}\n${punten}`
			};
		});
	}

	async #verstuur(vraag: string): Promise<void> {
		if (!browser) return;

		this.#controller?.abort();
		const controller = new AbortController();
		this.#controller = controller;
		this.lopend = true;
		this.fout = null;

		try {
			const answer = await chat(
				{ messages: this.#historie(), filters: this.filters },
				controller.signal
			);
			if (controller.signal.aborted) return;

			const turn: AnswerTurn = {
				id: maakId('antwoord'),
				role: 'assistant',
				vraag,
				answer,
				score: null
			};
			this.turns = [...this.turns, turn];
			this.actiefAntwoordId = turn.id;
			this.actieveBronId = null;
			this.bronnenOpen = false;
			this.#bewaarHuidige();
		} catch (error) {
			if (controller.signal.aborted || isAfgebroken(error)) return;
			this.fout = beschrijfFout(error);
		} finally {
			if (this.#controller === controller) {
				this.#controller = null;
				this.lopend = false;
			}
		}
	}

	/** Zet de huidige state bovenaan de gesprekkenlijst en bewaar hem. */
	#bewaarHuidige(): void {
		if (!browser || this.turns.length === 0) return;

		const eersteVraag = eersteVraagUit(this.turns);
		const gesprek: Gesprek = {
			id: this.actiefGesprekId,
			titel: titelVanVraag(eersteVraag ?? ''),
			// eslint-disable-next-line svelte/prefer-svelte-reactivity -- tijdstempel is data, geen UI-state
			bijgewerkt: new Date().toISOString(),
			turns: this.turns,
			filters: this.filters
		};

		this.gesprekken = [gesprek, ...this.gesprekken.filter((item) => item.id !== gesprek.id)].slice(
			0,
			MAX_GESPREKKEN
		);
		this.#schrijfOpslag();
	}

	#schrijfOpslag(): void {
		let teBewaren = this.gesprekken;
		let json = JSON.stringify({ versie: OPSLAG_VERSIE, gesprekken: teBewaren });

		// localStorage is klein: laat de oudste gesprekken vallen tot het past.
		while (json.length > MAX_OPSLAG_TEKENS && teBewaren.length > 1) {
			teBewaren = teBewaren.slice(0, -1);
			json = JSON.stringify({ versie: OPSLAG_VERSIE, gesprekken: teBewaren });
		}
		if (json.length > MAX_OPSLAG_TEKENS) return;

		schrijfOpslag(OPSLAG_SLEUTEL, json);
	}
}
