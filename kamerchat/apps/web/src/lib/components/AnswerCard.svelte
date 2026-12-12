<script lang="ts">
	/**
	 * Antwoordkaart.
	 *
	 * Bij `beantwoord` tonen we de samenvatting en de punten, elk met citaatchips.
	 * Bij `onzeker` of `buiten_scope` tonen we géén gewoon antwoord maar een
	 * eerlijke kaart met de tekst uit `samenvatting` en de gevonden bronnen als
	 * suggestie. Duim omhoog/omlaag hoort bij elk antwoord.
	 */
	import { demo } from '../api/client';
	import CitationChip from './CitationChip.svelte';
	import { formatteerAantal, formatteerDatum, sprekerLabel } from '../format';
	import { bronNummers, uniekeBronnen } from '../sources';
	import type { AnswerTurn } from '../stores/chat.svelte';
	import type { AnswerStatus, FeedbackScore } from '../types';

	interface Props {
		turn: AnswerTurn;
		actieveBronId: string | null;
		lopend: boolean;
		onbron: (antwoordId: string, bronId: string) => void;
		ontoonbronnen: (antwoordId: string) => void;
		onvervolgvraag: (vraag: string) => void;
		onfeedback: (turnId: string, score: FeedbackScore) => void;
	}

	let { turn, actieveBronId, lopend, onbron, ontoonbronnen, onvervolgvraag, onfeedback }: Props =
		$props();

	const answer = $derived(turn.answer);
	const bronnen = $derived.by(() => uniekeBronnen(answer));
	const nummers = $derived.by(() => bronNummers(answer));
	const beantwoord = $derived(answer.status === 'beantwoord');

	const kopId = $derived(`antwoord-${turn.id}-kop`);
	const statusTekst = $derived(statusLabel(answer.status));

	function statusLabel(status: AnswerStatus): string {
		switch (status) {
			case 'beantwoord':
				return demo ? 'Letterlijk citaat' : 'Geverifieerd';
			case 'onzeker':
				return 'Onzeker';
			case 'buiten_scope':
				return 'Buiten de bron';
		}
	}

	/** Leesbare omschrijving van een bron, voor het aria-label van een chip. */
	function beschrijving(bronId: string): string {
		const bron = bronnen.find((item) => item.chunk_id === bronId);
		if (bron === undefined) return 'onbekende bron';
		const spreker = sprekerLabel(bron.metadata.spreker_naam, bron.metadata.spreker_fractie);
		return `${spreker}, ${formatteerDatum(bron.metadata.datum)}`;
	}
</script>

{#snippet duim(omlaag: boolean)}
	<svg
		viewBox="0 0 24 24"
		class="h-4 w-4 {omlaag ? 'rotate-180' : ''}"
		fill="none"
		stroke="currentColor"
		stroke-width="1.7"
		stroke-linecap="round"
		stroke-linejoin="round"
		aria-hidden="true"
		focusable="false"
	>
		<path d="M7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3" />
		<path d="M7 11l4-8a2 2 0 0 1 3.6 1.1L14 9h5.2a2 2 0 0 1 2 2.4l-1.3 7.4A2 2 0 0 1 18 20.5H7z" />
	</svg>
{/snippet}

<article aria-labelledby={kopId} class="rounded-lg border border-line bg-surface">
	<header class="flex flex-wrap items-center justify-between gap-2 border-b border-line px-3 py-2">
		<div class="flex flex-wrap items-center gap-2">
			<span
				class="inline-flex items-center rounded-full border border-line-strong bg-surface-2 px-2 py-0.5 text-[0.7rem] font-medium uppercase tracking-wide text-muted"
				>{statusTekst}</span
			>
			<h3 id={kopId} tabindex="-1" class="text-sm font-semibold">
				{beantwoord ? 'Antwoord' : 'Geen onderbouwd antwoord'}
			</h3>
		</div>
		{#if bronnen.length > 0}
			<p class="text-xs text-muted">bronnen: {formatteerAantal(bronnen.length)}</p>
		{/if}
	</header>

	<div class="p-3">
		<p class="text-[0.95rem] leading-relaxed text-ink">{answer.samenvatting}</p>

		{#if beantwoord}
			{#if answer.punten.length > 0}
				<ul class="mt-3 space-y-2">
					{#each answer.punten as punt, puntIndex (puntIndex)}
						<li class="text-[0.95rem] leading-relaxed">
							{punt.tekst}
							{#if punt.bron_ids.length > 0}
								<span class="ml-1 inline-flex flex-wrap items-baseline gap-1">
									{#each punt.bron_ids as bronId (bronId)}
										{@const nummer = nummers.get(bronId)}
										{#if nummer !== undefined}
											<CitationChip
												{nummer}
												beschrijving={beschrijving(bronId)}
												actief={bronId === actieveBronId}
												onactiveren={() => onbron(turn.id, bronId)}
											/>
										{/if}
									{/each}
								</span>
							{/if}
						</li>
					{/each}
				</ul>
			{/if}
		{:else}
			<p class="mt-2 text-sm text-muted">
				{answer.status === 'onzeker'
					? 'De zoekopdracht leverde geen onderbouwd antwoord op.'
					: 'Deze vraag valt buiten de geïndexeerde verslagen van de Tweede Kamer.'}
				{#if bronnen.length > 0}
					Bedoelde je een van de fragmenten hieronder?
				{/if}
			</p>
			{#if bronnen.length > 0}
				<h4 class="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">
					Gevonden fragmenten
				</h4>
				<ul class="mt-1 space-y-1">
					{#each bronnen as bron, index (bron.chunk_id)}
						<li>
							<button
								type="button"
								class="w-full rounded-md border border-line px-2 py-1 text-left text-sm hover:bg-surface-3"
								onclick={() => onbron(turn.id, bron.chunk_id)}
							>
								<span class="font-mono text-xs text-muted">[{index + 1}]</span>
								{sprekerLabel(bron.metadata.spreker_naam, bron.metadata.spreker_fractie)}
								<span aria-hidden="true">·</span>
								{formatteerDatum(bron.metadata.datum)}
							</button>
						</li>
					{/each}
				</ul>
			{/if}
		{/if}

		{#if answer.voorbehouden.length > 0}
			<div class="mt-3 rounded-md border border-line bg-surface-2 p-2">
				<h4 class="text-xs font-semibold uppercase tracking-wide text-muted">Let op</h4>
				<ul class="mt-1 list-disc space-y-1 pl-5 text-sm">
					{#each answer.voorbehouden as voorbehoud, index (index)}
						<li>{voorbehoud}</li>
					{/each}
				</ul>
			</div>
		{/if}

		{#if answer.vervolgvragen.length > 0}
			<div class="mt-3">
				<h4 class="text-xs font-semibold uppercase tracking-wide text-muted">Vervolgvragen</h4>
				<ul class="mt-1 flex flex-wrap gap-2">
					{#each answer.vervolgvragen as vraag, index (index)}
						<li>
							<button
								type="button"
								class="rounded-full border border-line-strong px-3 py-1 text-left text-xs hover:bg-surface-3 disabled:opacity-50"
								disabled={lopend}
								onclick={() => onvervolgvraag(vraag)}
							>
								{vraag}
							</button>
						</li>
					{/each}
				</ul>
			</div>
		{/if}

		{#if answer.verifier_notes.length > 0}
			<details class="mt-3 text-xs text-muted">
				<summary class="cursor-pointer">Controle door het systeem</summary>
				<ul class="mt-1 list-disc space-y-1 pl-5">
					{#each answer.verifier_notes as notitie, index (index)}
						<li>{notitie}</li>
					{/each}
				</ul>
			</details>
		{/if}

		{#if bronnen.length > 0}
			<button
				type="button"
				class="mt-3 rounded-md border border-line-strong px-2 py-1 text-xs font-medium hover:bg-surface-3"
				onclick={() => ontoonbronnen(turn.id)}
			>
				Bekijk {bronnen.length === 1 ? 'de bron' : formatteerAantal(bronnen.length) + ' bronnen'}
				<span aria-hidden="true">↓</span>
			</button>
		{/if}
	</div>

	<div class="flex flex-wrap items-center gap-2 border-t border-line px-3 py-2">
		<span class="text-xs text-muted">Was dit antwoord nuttig?</span>
		<button
			type="button"
			class="inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs {turn.score === 1
				? 'border-ink bg-ink text-white'
				: 'border-line-strong hover:bg-surface-3'}"
			aria-pressed={turn.score === 1}
			onclick={() => onfeedback(turn.id, 1)}
		>
			{@render duim(false)}
			Nuttig
		</button>
		<button
			type="button"
			class="inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs {turn.score === -1
				? 'border-ink bg-ink text-white'
				: 'border-line-strong hover:bg-surface-3'}"
			aria-pressed={turn.score === -1}
			onclick={() => onfeedback(turn.id, -1)}
		>
			{@render duim(true)}
			Niet nuttig
		</button>
		<span class="text-xs text-muted" role="status">
			{#if turn.score !== null}Bedankt voor je feedback.{/if}
		</span>
	</div>
</article>
