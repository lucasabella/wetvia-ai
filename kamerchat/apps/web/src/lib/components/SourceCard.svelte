<script lang="ts">
	/**
	 * Bronkaart: spreker, fractie, datum, tijd, vergadering, agendapunt en de
	 * letterlijke passage. De kaart is focusbaar zodat een citaatchip er met
	 * toetsenbord en schermlezer naartoe kan springen.
	 */
	import {
		formatteerDatum,
		formatteerTijd,
		publicatieLabel,
		sprekerLabel,
		veiligeUrl
	} from '../format';
	import type { Source } from '../types';

	interface Props {
		bron: Source;
		/** Volgnummer in het antwoord. */
		nummer: number;
		/** Id van het antwoord; houdt DOM-id's uniek over meerdere antwoorden. */
		antwoordId: string;
		/** Letterlijk citaat uit het antwoord, als dat er is. */
		citaat: string | undefined;
		actief: boolean;
	}

	let { bron, nummer, antwoordId, citaat, actief }: Props = $props();

	const metadata = $derived(bron.metadata);
	const url = $derived(veiligeUrl(metadata.bron_url));
	const tijd = $derived(formatteerTijd(metadata.tijd_begin));
	const publicatie = $derived(publicatieLabel(metadata.publicatiestatus));
	const passage = $derived((citaat ?? bron.tekst).trim());
	const isLang = $derived(passage.length > 420);

	let uitgeklapt = $state(false);
	const zichtbaar = $derived(
		isLang && !uitgeklapt ? `${passage.slice(0, 420).trimEnd()}…` : passage
	);

	const domId = $derived(`bron-${antwoordId}-${bron.chunk_id}`);
	const titelId = $derived(`${domId}-titel`);

	let kaart = $state<HTMLElement | null>(null);

	$effect(() => {
		if (!actief) return;
		const element = kaart;
		if (element === null) return;
		const rustig =
			typeof globalThis.matchMedia === 'function' &&
			globalThis.matchMedia('(prefers-reduced-motion: reduce)').matches;
		element.scrollIntoView({ behavior: rustig ? 'auto' : 'smooth', block: 'start' });
		element.focus({ preventScroll: true });
	});
</script>

<article
	id={domId}
	bind:this={kaart}
	tabindex="-1"
	aria-labelledby={titelId}
	class="scroll-mt-4 rounded-lg border bg-surface p-3 transition-colors {actief
		? 'border-ink ring-2 ring-ink/15'
		: 'border-line'}"
>
	<h3 id={titelId} class="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-sm font-semibold">
		<span
			class="inline-flex h-5 min-w-5 items-center justify-center rounded border border-line-strong bg-surface-2 px-1 font-mono text-[0.7rem] font-normal text-muted"
			aria-hidden="true">[{nummer}]</span
		>
		<span>{sprekerLabel(metadata.spreker_naam, metadata.spreker_fractie)}</span>
		{#if metadata.spreker_functie.trim() !== ''}
			<span class="text-xs font-normal text-muted">{metadata.spreker_functie}</span>
		{/if}
	</h3>

	<dl class="mt-2 space-y-1 text-xs text-muted">
		<div class="flex flex-wrap gap-x-2">
			<dt class="sr-only">Datum en tijd</dt>
			<dd class="flex flex-wrap items-baseline gap-x-2">
				<span>{formatteerDatum(metadata.datum)}</span>
				{#if tijd !== ''}<span>{tijd} uur</span>{/if}
			</dd>
		</div>
		<div class="flex flex-wrap gap-x-2">
			<dt class="sr-only">Vergadering</dt>
			<dd>
				{#if metadata.vergadering_soort.trim() !== ''}
					<span class="font-medium text-ink">{metadata.vergadering_soort}:</span>
				{/if}
				{metadata.vergadering_titel.trim() !== '' ? metadata.vergadering_titel : 'zonder titel'}
			</dd>
		</div>
		{#if metadata.agendapunt_titel.trim() !== '' || metadata.agendapunt_onderwerp.trim() !== ''}
			<div class="flex flex-wrap gap-x-2">
				<dt class="sr-only">Agendapunt</dt>
				<dd>
					{metadata.agendapunt_titel.trim() !== ''
						? metadata.agendapunt_titel
						: metadata.agendapunt_onderwerp}
				</dd>
			</div>
		{/if}
	</dl>

	<figure class="mt-3 border-l-2 border-line-strong pl-3">
		<figcaption class="text-[0.7rem] uppercase tracking-wide text-muted">
			{citaat === undefined ? 'Passage uit het verslag' : 'Letterlijk citaat'}
		</figcaption>
		<blockquote class="mt-1 font-serif text-sm leading-relaxed text-ink">{zichtbaar}</blockquote>
		{#if isLang}
			<button
				type="button"
				class="mt-1 text-xs text-ink underline underline-offset-2 hover:no-underline"
				aria-expanded={uitgeklapt}
				onclick={() => (uitgeklapt = !uitgeklapt)}
			>
				{uitgeklapt ? 'Minder tonen' : 'Volledige passage tonen'}
			</button>
		{/if}
	</figure>

	<div class="mt-3 flex flex-wrap items-center justify-between gap-2">
		<span
			class="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface-2 px-2 py-0.5 text-[0.7rem] text-muted"
		>
			<span
				class="h-1.5 w-1.5 rounded-full {publicatie === 'gecorrigeerd'
					? 'bg-ink'
					: 'border border-muted'}"
				aria-hidden="true"
			></span>
			{publicatie === 'onbekend' ? 'status onbekend' : publicatie}
			<span class="sr-only">
				{#if publicatie === 'gecorrigeerd'}verslag, gecontroleerd{:else if publicatie === 'ongecontroleerd'}verslag,
					nog niet gecontroleerd{/if}
			</span>
		</span>

		{#if url !== null}
			<a
				href={url}
				target="_blank"
				rel="external noopener noreferrer"
				class="text-xs font-medium text-ink underline underline-offset-2 hover:no-underline"
				>Open officieel verslag <span aria-hidden="true">↗</span><span class="sr-only">
					(opent in een nieuw tabblad)</span
				></a
			>
		{:else}
			<p class="text-xs text-muted">Geen link naar het officiële verslag beschikbaar.</p>
		{/if}
	</div>
</article>
