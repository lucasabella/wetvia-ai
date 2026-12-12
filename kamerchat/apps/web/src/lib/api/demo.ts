import records from './sample.json';
import type { ChatRequest, Source, SpeakersResponse, VerifiedAnswer } from '../types';

const stop = new Set(
	'de het een wat wie zei zeggen welke over van voor vindt te er in op aan den dat is ik met hij zij en zijn wordt werd dit door heeft hoe bij volgens vraag waren kun je mij waarom uit om sprak tijdens kamer tweede standpunt debat'.split(
		' '
	)
);
function words(text: string) {
	return (
		text
			.toLowerCase()
			.match(/[\p{L}\p{N}]+/gu)
			?.filter((t) => t.length >= 2 && !stop.has(t)) ?? []
	);
}

export function speakers(q: string): SpeakersResponse {
	const sprekers: SpeakersResponse['sprekers'] = [];
	for (const { metadata: m } of records) {
		if (!m.spreker_naam.toLowerCase().includes(q.toLowerCase())) continue;
		const entry = sprekers.find((s) => s.naam === m.spreker_naam);
		if (entry) entry.aantal++;
		else sprekers.push({ naam: m.spreker_naam, fractie: m.spreker_fractie, aantal: 1 });
	}
	return { sprekers };
}

function match(source: Source, terms: string[]) {
	const m = source.metadata;
	const speaker = words(m.spreker_naam + ' ' + m.spreker_fractie);
	const text = words(source.tekst);
	return terms.filter(
		(t) => speaker.includes(t) || text.some((w) => w === t || (t.length >= 4 && w.includes(t)))
	).length;
}

export function extracts({ messages, filters }: ChatRequest): VerifiedAnswer {
	const terms = [...new Set(words(messages.at(-1)?.content ?? ''))];
	const hits = records
		.filter(
			({ metadata: m }) =>
				(!filters.van || m.datum >= filters.van) &&
				(!filters.tot || m.datum <= filters.tot) &&
				(!filters.fractie || m.spreker_fractie.toLowerCase() === filters.fractie.toLowerCase()) &&
				(!filters.spreker || m.spreker_naam.toLowerCase().includes(filters.spreker.toLowerCase()))
		)
		.map((source) => ({ source, score: match(source, terms) }))
		.filter((h) => h.score > 0 && h.score >= terms.length * 0.65)
		.sort((a, b) => b.score - a.score)
		.slice(0, 3);
	const bronnen = hits.map((h) => h.source);
	return {
		status: bronnen.length ? 'beantwoord' : 'onzeker',
		samenvatting: bronnen.length
			? 'Gevonden in de geselecteerde verslagen'
			: 'Geen passende passage in de demo. Probeer ‘huurverhoging’ of ‘dakloosheid’, of wis de filters.',
		punten: bronnen.map(({ metadata: m, tekst, chunk_id }) => ({
			tekst: m.spreker_naam + ' (' + m.spreker_fractie + ') — “' + tekst + '”',
			bron_ids: [chunk_id]
		})),
		bronnen,
		citaten: bronnen.map((s) => ({ bron_id: s.chunk_id, quote: s.tekst })),
		voorbehouden: [],
		vervolgvragen: [],
		verifier_notes: []
	};
}
