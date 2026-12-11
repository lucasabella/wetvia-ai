/**
 * Weergavehulpjes: Nederlandse datums, tijden, fracties en versiestatus.
 *
 * Datums worden bewust met de hand uit een `YYYY-MM-DD`-string gehaald en in UTC
 * geformatteerd. Zo is de uitvoer op de server en in de browser identiek en
 * verschuift een datum niet door de tijdzone.
 */

const LANGE_DATUM = new Intl.DateTimeFormat('nl-NL', {
	day: 'numeric',
	month: 'long',
	year: 'numeric',
	timeZone: 'UTC'
});

const KORTE_DATUM = new Intl.DateTimeFormat('nl-NL', {
	day: 'numeric',
	month: 'short',
	year: 'numeric',
	timeZone: 'UTC'
});

const AANTAL = new Intl.NumberFormat('nl-NL');

const DATUM_PATROON = /^(\d{4})-(\d{2})-(\d{2})/;

/** Parseert het datumdeel van een ISO-string naar een UTC-datum. */
function parseDatum(waarde: string): Date | null {
	const match = DATUM_PATROON.exec(waarde.trim());
	if (match === null) return null;
	const [, jaar, maand, dag] = match;
	const datum = new Date(Date.UTC(Number(jaar), Number(maand) - 1, Number(dag)));
	return Number.isNaN(datum.getTime()) ? null : datum;
}

/** "12 juni 2024"; valt terug op de ruwe waarde als de datum onleesbaar is. */
export function formatteerDatum(waarde: string): string {
	const datum = parseDatum(waarde);
	return datum === null ? waarde.trim() : LANGE_DATUM.format(datum);
}

/** "12 jun 2024", voor compacte plekken zoals de gesprekkenlijst. */
export function formatteerDatumKort(waarde: string): string {
	const datum = parseDatum(waarde);
	return datum === null ? waarde.trim() : KORTE_DATUM.format(datum);
}

/** "14.30" uit "14:30", "14:30:00" of "2024-06-12T14:30:00"; leeg als het niet lukt. */
export function formatteerTijd(waarde: string): string {
	const match = /(\d{1,2}):(\d{2})/.exec(waarde);
	if (match === null) return '';
	const [, uur, minuut] = match;
	return `${String(Number(uur)).padStart(2, '0')}.${minuut}`;
}

/** "1.234" met duizendtallen. */
export function formatteerAantal(waarde: number): string {
	return AANTAL.format(waarde);
}

/** Fractie zonder waarde wordt eerlijk benoemd, niet weggelaten. */
export function fractieLabel(fractie: string): string {
	const schoon = fractie.trim();
	return schoon === '' ? 'zonder fractie' : schoon;
}

/** "Naam (Fractie)" of alleen de naam. */
export function sprekerLabel(naam: string, fractie: string): string {
	const schoneNaam = naam.trim() === '' ? 'Onbekende spreker' : naam.trim();
	const schoneFractie = fractie.trim();
	return schoneFractie === '' ? schoneNaam : `${schoneNaam} (${schoneFractie})`;
}

/** Versiestatus van het verslag, in de taal van de UI. */
export type PublicatieLabel = 'gecorrigeerd' | 'ongecontroleerd' | 'onbekend';

export function publicatieLabel(status: string): PublicatieLabel {
	const schoon = status.trim().toLowerCase();
	if (schoon === '') return 'onbekend';
	if (schoon === 'casco' || schoon.includes('onge') || schoon.includes('ongecorrigeerd')) {
		return 'ongecontroleerd';
	}
	if (schoon.includes('gecorrigeerd')) return 'gecorrigeerd';
	return 'onbekend';
}

/** Titel van een gesprek: de eerste vraag, ingekort. */
export function titelVanVraag(vraag: string): string {
	const schoon = vraag.replace(/\s+/g, ' ').trim();
	if (schoon === '') return 'Nieuw gesprek';
	return schoon.length > 60 ? `${schoon.slice(0, 57).trimEnd()}…` : schoon;
}

/**
 * Alleen http(s)-URL's zijn veilig om als link te gebruiken; de metadata komt
 * van de server en mag nooit `javascript:` of `data:` worden.
 */
export function veiligeUrl(waarde: string): string | null {
	const schoon = waarde.trim();
	if (schoon === '') return null;
	try {
		const url = new URL(schoon);
		return url.protocol === 'http:' || url.protocol === 'https:' ? url.toString() : null;
	} catch {
		return null;
	}
}
