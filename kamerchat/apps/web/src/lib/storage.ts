/**
 * Dunne laag om `localStorage`.
 *
 * `localStorage` bestaat niet tijdens SSR en kan vol of geblokkeerd zijn
 * (privémodus). Alle fouten slikken we in: het gesprek werkt dan gewoon, alleen
 * zonder geschiedenis.
 */

import { browser } from '$app/environment';

/** Lees een waarde; `null` als er niets staat of opslag niet beschikbaar is. */
export function leesOpslag(sleutel: string): string | null {
	if (!browser) return null;
	try {
		return globalThis.localStorage.getItem(sleutel);
	} catch {
		return null;
	}
}

/** Schrijf een waarde; geeft `false` als dat niet lukt (bijv. quota vol). */
export function schrijfOpslag(sleutel: string, waarde: string): boolean {
	if (!browser) return false;
	try {
		globalThis.localStorage.setItem(sleutel, waarde);
		return true;
	} catch {
		return false;
	}
}
