<script lang="ts">
	/**
	 * Berichtenlijst met invoerloze staten: leeg, bezig en fout.
	 *
	 * Het antwoordblok heeft `aria-live="polite"`, zodat een nieuw antwoord wordt
	 * voorgelezen zonder de focus uit het invoerveld te trekken. De laadindicator
	 * is een tekstregel met `role="status"`, geen typewriter-effect.
	 */

	import AnswerCard from './AnswerCard.svelte';
	import type { Turn } from '../stores/chat.svelte';
	import type { FeedbackScore } from '../types';

	interface Props {
		turns: Turn[];
		actieveBronId: string | null;
		lopend: boolean;
		fout: string | null;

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

		onbron,
		ontoonbronnen,
		onvervolgvraag,
		onfeedback,
		onopnieuw
	}: Props = $props();
</script>

<div class="space-y-3">
	<ol
		class="relative space-y-7"
		aria-live="polite"
		aria-relevant="additions text"
		aria-label="Gesprek"
	>
		{#each turns as turn (turn.id)}
			<li>
				{#if turn.role === 'user'}
					<div class="ml-auto w-fit max-w-[90%] rounded-3xl bg-surface-3 px-5 py-3 text-ink">
						<p class="sr-only">Jij vroeg:</p>
						<p class="whitespace-pre-line text-[15px] leading-relaxed">{turn.content}</p>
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
