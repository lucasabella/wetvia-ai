/**
 * Bronnen van een antwoord, op één plek bepaald.
 *
 * De citaatchips in het antwoord en de kaarten in het bronnenpaneel moeten
 * hetzelfde nummer voor dezelfde chunk gebruiken. Daarom rekenen beide met
 * dezelfde functies, inclusief het weglaten van dubbele chunks.
 */

import type { Citation, Source, VerifiedAnswer } from '$lib/types';

/** Bronnen zonder dubbele `chunk_id`, in de volgorde van het antwoord. */
export function uniekeBronnen(antwoord: VerifiedAnswer): Source[] {
	const gezien = new Set<string>();
	const uniek: Source[] = [];
	for (const bron of antwoord.bronnen) {
		if (gezien.has(bron.chunk_id)) continue;
		gezien.add(bron.chunk_id);
		uniek.push(bron);
	}
	return uniek;
}

/** `chunk_id` → volgnummer (1-based) in het bronnenpaneel. */
export function bronNummers(antwoord: VerifiedAnswer): Map<string, number> {
	const nummers = new Map<string, number>();
	uniekeBronnen(antwoord).forEach((bron, index) => {
		nummers.set(bron.chunk_id, index + 1);
	});
	return nummers;
}

/** `chunk_id` → het eerste letterlijke citaat bij die chunk. */
export function citatenPerBron(antwoord: VerifiedAnswer): Map<string, string> {
	const perBron = new Map<string, string>();
	const alle: Citation[] = antwoord.citaten;
	for (const citaat of alle) {
		if (!perBron.has(citaat.bron_id)) perBron.set(citaat.bron_id, citaat.quote);
	}
	return perBron;
}
