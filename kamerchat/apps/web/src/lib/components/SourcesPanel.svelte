<script lang="ts">
	/**
	 * Bronnenpaneel. Op desktop de rechterkolom; op mobiel een uitschuifbare
	 * sheet onder het antwoord. De kaarten zijn dezelfde objecten als de
	 * citaatchips: klik op `[2]` en de juiste passage staat open.
	 */
	import SourceCard from './SourceCard.svelte';
	import { formatteerAantal } from '$lib/format';
	import { citatenPerBron, uniekeBronnen } from '$lib/sources';
	import type { AnswerTurn } from '$lib/stores/chat.svelte';

	interface Props {
		antwoord: AnswerTurn | null;
		actieveBronId: string | null;
		open: boolean;
		onklap: (open: boolean) => void;
	}

	let { antwoord, actieveBronId, open, onklap }: Props = $props();

	const bronnen = $derived.by(() => (antwoord === null ? [] : uniekeBronnen(antwoord.answer)));
	const citaten = $derived.by(() =>
		antwoord === null ? new Map<string, string>() : citatenPerBron(antwoord.answer)
	);
</script>

{#if open}
	<button
		type="button"
		aria-label="Bronnen sluiten"
		class="fixed inset-0 z-30 bg-ink/25 lg:hidden"
		onclick={() => onklap(false)}
	></button>
{/if}

<section
	aria-labelledby="bronnen-kop"
	class="scroll-mt-4 rounded-lg border border-line bg-surface {open
		? 'fixed inset-x-0 bottom-0 z-40 flex max-h-[85dvh] flex-col shadow-2xl'
		: ''} lg:static lg:z-auto lg:flex lg:h-full lg:max-h-none lg:min-h-0 lg:flex-col lg:shadow-none"
>
	<div class="flex items-center justify-between gap-2 border-b border-line px-3 py-2">
		<h2 id="bronnen-kop" class="text-sm font-semibold">
			Bronnen
			{#if bronnen.length > 0}
				<span class="font-normal text-muted">({formatteerAantal(bronnen.length)})</span>
			{/if}
		</h2>
		<button
			type="button"
			class="rounded-md border border-line-strong px-2 py-1 text-xs font-medium text-ink hover:bg-surface-3 lg:hidden"
			aria-expanded={open}
			aria-controls="bronnen-inhoud"
			onclick={() => onklap(!open)}
		>
			{open ? 'Sluiten' : 'Tonen'}
		</button>
	</div>

	<div
		id="bronnen-inhoud"
		class="min-h-0 flex-1 overflow-y-auto p-3 {open ? 'block' : 'hidden'} lg:block"
	>
		{#if antwoord === null}
			<p class="text-sm text-muted">
				Stel een vraag. De bronnen van het antwoord verschijnen hier: spreker, fractie, datum,
				tijd, vergadering en de letterlijke passage.
			</p>
		{:else if bronnen.length === 0}
			<p class="text-sm text-muted">
				Dit antwoord heeft geen bronfragmenten. Dat betekent dat de vraag waarschijnlijk buiten
				de geïndexeerde verslagen valt.
			</p>
		{:else}
			<p class="mb-3 text-xs text-muted">
				De nummers horen bij de citaatchips in het antwoord. Elke passage komt letterlijk uit
				het verslag van de vergadering.
			</p>
			<ul class="space-y-3">
				{#each bronnen as bron, index (bron.chunk_id)}
					<li>
						<SourceCard
							{bron}
							nummer={index + 1}
							antwoordId={antwoord.id}
							citaat={citaten.get(bron.chunk_id)}
							actief={bron.chunk_id === actieveBronId}
						/>
					</li>
				{/each}
			</ul>
		{/if}
	</div>
</section>
