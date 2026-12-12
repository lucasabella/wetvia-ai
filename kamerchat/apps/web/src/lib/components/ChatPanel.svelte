<script lang="ts">
	/**
	 * Chatpaneel: de filtercontext, het gesprek, de invoer en de laad-/foutstatus.
	 * Enter verstuurt; Shift+Enter maakt een nieuwe regel. Geen typewriter-effect:
	 * een antwoord verschijnt in één keer, met een tekstregel zolang het loopt.
	 */
	import { demo } from '../api/client';
	import MessageList from './MessageList.svelte';
	import { formatteerDatumKort } from '../format';
	import type { ChatStore } from '../stores/chat.svelte';

	interface Props {
		store: ChatStore;
	}

	let { store }: Props = $props();

	const voorbeelden = demo
		? [
				'Wat zei Beckerman over de huurverhoging?',
				'Wie sprak over dakloosheid?',
				'Wat zei Ergin over onlinedata?'
			]
		: [
				'Wat zei Wilders over asiel in het debat van 12 juni 2024?',
				'Wat was het standpunt van D66 over de Spreidingswet?',
				'Wat gebeurde er in de regeling van werkzaamheden van 3 oktober 2018?'
			];

	let lijst = $state<HTMLDivElement>();
	const laatsteId = $derived(store.turns.at(-1)?.id);
	$effect(() => {
		if (!laatsteId || !lijst || lijst.scrollHeight <= lijst.clientHeight) return;
		const laatste = lijst.querySelector<HTMLElement>('ol > li:last-child');
		if (laatste)
			lijst.scrollTop =
				laatste.getBoundingClientRect().top -
				lijst.getBoundingClientRect().top +
				lijst.scrollTop -
				12;
	});

	let invoer = $state('');
	let veld = $state<HTMLTextAreaElement | null>(null);

	const kanVersturen = $derived(invoer.trim() !== '' && !store.lopend && store.filtersGeldig);

	async function verstuur(): Promise<void> {
		if (!kanVersturen) return;
		const tekst = invoer;
		invoer = '';
		await store.vraagStellen(tekst);
		veld?.focus();
	}

	function bijToets(event: KeyboardEvent): void {
		if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
		event.preventDefault();
		void verstuur();
	}

	function filterSamenvatting(): string[] {
		const regels: string[] = [];
		const { van, tot, fractie, spreker } = store.filters;
		if (van !== undefined || tot !== undefined) {
			const vanTekst = van === undefined ? 'geen begin' : formatteerDatumKort(van);
			const totTekst = tot === undefined ? 'nu' : formatteerDatumKort(tot);
			regels.push(`periode: ${vanTekst} – ${totTekst}`);
		}
		if (fractie !== undefined) regels.push(`fractie: ${fractie}`);
		if (spreker !== undefined) regels.push(`spreker: ${spreker}`);
		return regels;
	}
</script>

<section
	aria-labelledby="chat-kop"
	aria-busy={store.lopend}
	class="flex flex-col rounded-lg border border-line bg-surface lg:h-full lg:min-h-0"
>
	<div class="flex flex-wrap items-center justify-between gap-2 border-b border-line px-3 py-2">
		<h2 id="chat-kop" class="text-sm font-semibold">Chat</h2>
		{#if store.heeftFilters}
			<div class="flex flex-wrap items-center gap-2 text-xs">
				{#each filterSamenvatting() as regel (regel)}
					<span
						class="inline-flex items-center rounded-full border border-line bg-surface-2 px-2 py-0.5 text-muted"
						>{regel}</span
					>
				{/each}
				<button
					type="button"
					class="text-ink underline underline-offset-2 hover:no-underline"
					onclick={() => store.wisFilters()}
				>
					Filters wissen
				</button>
			</div>
		{/if}
	</div>

	<div bind:this={lijst} class="px-3 py-3 lg:min-h-0 lg:flex-1 lg:overflow-y-auto">
		<MessageList
			turns={store.turns}
			actieveBronId={store.actieveBronId}
			lopend={store.lopend}
			fout={store.fout}
			{voorbeelden}
			onbron={(antwoordId, bronId) => store.openBron(antwoordId, bronId)}
			ontoonbronnen={(antwoordId) => store.toonBronnen(antwoordId)}
			onvervolgvraag={(vraag) => void store.vraagStellen(vraag)}
			onfeedback={(turnId, score) => void store.geefFeedback(turnId, score)}
			onopnieuw={() => void store.opnieuwProberen()}
		/>
	</div>

	<form
		class="border-t border-line px-3 py-3"
		onsubmit={(event) => {
			event.preventDefault();
			void verstuur();
		}}
	>
		<label for="chat-invoer" class="text-sm font-medium">Je vraag</label>
		<div class="mt-1 flex flex-col gap-2 sm:flex-row sm:items-end">
			<textarea
				id="chat-invoer"
				bind:this={veld}
				bind:value={invoer}
				rows="2"
				class="w-full resize-y rounded-md border border-line-strong bg-surface px-3 py-2 text-sm text-ink placeholder:text-muted"
				placeholder={voorbeelden[0]}
				aria-describedby="chat-hint"
				onkeydown={bijToets}
			></textarea>
			<button
				type="submit"
				class="rounded-md bg-ink px-4 py-2 text-sm font-medium text-white hover:bg-neutral-800 disabled:opacity-50 sm:w-auto"
				disabled={!kanVersturen}
			>
				{store.lopend ? 'Bezig…' : 'Vraag'}
			</button>
		</div>
		<p id="chat-hint" class="mt-1 text-xs text-muted">
			Enter verstuurt, Shift+Enter maakt een nieuwe regel. {demo
				? 'De demo zoekt per vraag in 18 fragmenten.'
				: 'Citaten worden gecontroleerd aan de hand van het verslag.'}
		</p>
		{#if !store.filtersGeldig}
			<p class="mt-1 text-xs font-medium text-danger" role="alert">
				De begindatum ligt na de einddatum. Pas de periode aan in het filterpaneel.
			</p>
		{/if}
	</form>
</section>
