<script lang="ts">
	/**
	 * Berichtenlijst met invoerloze staten: leeg, bezig en fout.
	 *
	 * Het antwoordblok heeft `aria-live="polite"`, zodat een nieuw antwoord wordt
	 * voorgelezen zonder de focus uit het invoerveld te trekken. De laadindicator
	 * is een tekstregel met `role="status"`, geen typewriter-effect.
	 */
	import { demo } from '../api/client';
	import AnswerCard from './AnswerCard.svelte';
	import type { Turn } from '../stores/chat.svelte';
	import type { FeedbackScore } from '../types';

	interface Props {
		turns: Turn[];
		actieveBronId: string | null;
		lopend: boolean;
		fout: string | null;
		voorbeelden: string[];
		onbron: (antwoordId: string, bronId: string) => void;
		ontoonbronnen: (antwoordId: string) => void;
		onvervolgvraag: (vraag: string) => void;
		onfeedback: (turnId: string, score: FeedbackScore) => void;
		onopnieuw: () => void;
	}

	let {
		turns,
		actieveBronId,
		lopend,
		fout,
		voorbeelden,
		onbron,
		ontoonbronnen,
		onvervolgvraag,
		onfeedback,
		onopnieuw
	}: Props = $props();
</script>

<div class="space-y-3">
	{#if turns.length === 0}
		<div class="rounded-lg border border-dashed border-line-strong bg-surface p-4">
			<h2 class="text-base font-semibold">Wat is er in de Tweede Kamer gezegd?</h2>
			<p class="mt-1 max-w-prose text-sm leading-relaxed text-muted">
				Stel een vraag over een debat, een spreker of een standpunt. Elk antwoord noemt de spreker,
				de fractie, de datum en het tijdstip, met een link naar het officiële verslag. Is er geen
				betrouwbaar antwoord, dan zegt Kamerchat dat.
			</p>
			<h3 class="mt-4 text-xs font-semibold uppercase tracking-wide text-muted">Voorbeeldvragen</h3>
			<ul class="mt-2 space-y-1">
				{#each voorbeelden as vraag (vraag)}
					<li>
						<button
							type="button"
							class="w-full rounded-md border border-line px-2 py-1 text-left text-sm hover:bg-surface-3"
							onclick={() => onvervolgvraag(vraag)}
						>
							{vraag}
						</button>
					</li>
				{/each}
			</ul>
			<p class="mt-2 text-xs text-muted">
				{#if demo}
					Klik op een vraag of typ zelf een onderwerp, zoals Oekraïne.
				{:else}
					Of een voorbeeldvraag antwoord oplevert, hangt af van wat er op dit moment geïndexeerd is.
				{/if}
			</p>
		</div>
	{/if}

	<ol class="space-y-4" aria-live="polite" aria-relevant="additions text" aria-label="Gesprek">
		{#each turns as turn (turn.id)}
			<li>
				{#if turn.role === 'user'}
					<div class="ml-auto max-w-[85%] rounded-lg rounded-br-sm bg-ink px-3 py-2 text-white">
						<p class="sr-only">Jij vroeg:</p>
						<p class="whitespace-pre-line text-sm leading-relaxed">{turn.content}</p>
					</div>
				{:else}
					<AnswerCard
						{turn}
						{actieveBronId}
						{lopend}
						{onbron}
						{ontoonbronnen}
						{onvervolgvraag}
						{onfeedback}
					/>
				{/if}
			</li>
		{/each}
	</ol>

	{#if lopend}
		<p
			class="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2 text-sm text-muted"
			role="status"
		>
			<span class="h-2 w-2 rounded-full bg-ink motion-safe:animate-pulse" aria-hidden="true"></span>
			Bezig met zoeken in de verslagen en controleren van de citaten…
		</p>
	{/if}

	{#if fout !== null}
		<div role="alert" class="rounded-lg border border-danger bg-surface p-3">
			<p class="text-sm font-semibold text-danger">Er ging iets mis</p>
			<p class="mt-1 text-sm text-ink">{fout}</p>
			<button
				type="button"
				class="mt-2 rounded-md bg-ink px-3 py-1.5 text-sm font-medium text-white hover:bg-neutral-800 disabled:opacity-50"
				disabled={lopend}
				onclick={onopnieuw}
			>
				Opnieuw proberen
			</button>
		</div>
	{/if}
</div>
