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
	import Icon from './Icon.svelte';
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

<article aria-labelledby={kopId}>
	<header>
		<span class="mark"><Icon name="chamber" size={17} /></span>
		<h3 id={kopId} tabindex="-1">Kamerchat</h3>
		<span class="status">{statusTekst}</span>
	</header>
	<div>
		{#if !demo || !beantwoord}
			<p class="text-[16px] leading-relaxed text-ink">{answer.samenvatting}</p>
		{/if}
		{#if beantwoord}
			{#if answer.punten.length > 0}
				<ul class="mt-3 space-y-5">
					{#each answer.punten as punt, puntIndex (puntIndex)}
						{@const source = demo
							? bronnen.find((b) => b.chunk_id === punt.bron_ids[0])
							: undefined}
						<li class="text-[16px] leading-relaxed">
							{#if source}
								<p class="byline">
									<strong
										>{sprekerLabel(
											source.metadata.spreker_naam,
											source.metadata.spreker_fractie
										)}</strong
									><span>{formatteerDatum(source.metadata.datum)}</span>
								</p>
								“{source.tekst}”
							{:else}
								{punt.tekst}
							{/if}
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
			{#if !demo}<p class="mt-2 text-sm text-muted">
					{answer.status === 'onzeker'
						? 'De zoekopdracht leverde geen onderbouwd antwoord op.'
						: 'Deze vraag valt buiten de geïndexeerde verslagen van de Tweede Kamer.'}
					{#if bronnen.length > 0}
						Bedoelde je een van de fragmenten hieronder?
					{/if}
				</p>{/if}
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
	</div>
	<div class="response-tools">
		{#if bronnen.length > 0}
			<button class="view" onclick={() => ontoonbronnen(turn.id)}>
				<Icon name="book" size={16} />Bekijk {bronnen.length === 1
					? 'de bron'
					: formatteerAantal(bronnen.length) + ' bronnen'}
			</button>
		{/if}
		{#each [1, -1] as score (score)}
			{@const label = score === 1 ? 'Nuttig' : 'Niet nuttig'}
			<button
				title={label}
				aria-label={label}
				aria-pressed={turn.score === score}
				onclick={() => onfeedback(turn.id, score === 1 ? 1 : -1)}
				>{@render duim(score === -1)}</button
			>
		{/each}
		<span role="status"
			>{#if turn.score !== null}Bedankt voor je feedback.{/if}</span
		>
	</div>
</article>

<style>
	header,
	.mark,
	.byline,
	.response-tools,
	button {
		display: flex;
		align-items: center;
		gap: 9px;
	}
	header {
		margin-bottom: 15px;
	}
	.mark {
		border-radius: 8px;
		background: var(--pine);
		color: white;
		width: 28px;
		height: 28px;
		justify-content: center;
	}
	h3 {
		font-size: 15px;
		font-weight: 600;
		letter-spacing: -0.03em;
	}
	.status,
	.byline span,
	.response-tools span {
		font-size: 12px;
		color: var(--muted);
	}
	.status {
		border-left: 1px solid var(--rule-chat);
		padding-left: 10px;
	}
	.byline {
		font-size: 14px;
		flex-wrap: wrap;
		margin-bottom: 6px;
		color: var(--pine);
		gap: 4px 12px;
	}
	.byline strong {
		font-weight: 600;
	}
	.response-tools {
		flex-wrap: wrap;
		margin-top: 16px;
		gap: 4px;
	}
	button {
		justify-content: center;
		min-height: 34px;
		min-width: 34px;
		border-radius: 9px;
		color: #62726a;
	}
	button:hover,
	button[aria-pressed='true'] {
		color: var(--pine);
		background: #e5efea;
	}
	.view {
		font-size: 13px;
		font-weight: 500;
		gap: 8px;
		padding: 0 12px;
		border: 1px solid #d8e3dc;
		color: var(--pine);
		margin-right: 5px;
		border-radius: 25px;
	}
</style>
