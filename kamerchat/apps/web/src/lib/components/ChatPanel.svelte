<script lang="ts">
	/**
	 * Chatpaneel: de filtercontext, het gesprek, de invoer en de laad-/foutstatus.
	 * Enter verstuurt; Shift+Enter maakt een nieuwe regel. Geen typewriter-effect:
	 * een antwoord verschijnt in één keer, met een tekstregel zolang het loopt.
	 */
	import { demo } from '../api/client';
	import Icon from './Icon.svelte';
	import Skyline from './Skyline.svelte';
	import FilterPanel from './FilterPanel.svelte';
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

	let filters: HTMLDialogElement;
	const empty = $derived(store.turns.length === 0);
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
		veld?.focus({ preventScroll: true });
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

<section class:empty aria-label="Chat" aria-busy={store.lopend}>
	{#if empty}
		<div class="opening">
			<Skyline />
			<h2>Wat zei de Tweede Kamer?</h2>
		</div>
	{:else}
		<div class="feed" bind:this={lijst}>
			<div class="measure">
				<MessageList
					turns={store.turns}
					actieveBronId={store.actieveBronId}
					lopend={store.lopend}
					fout={store.fout}
					onbron={(antwoordId, bronId) => store.openBron(antwoordId, bronId)}
					ontoonbronnen={(antwoordId) => store.toonBronnen(antwoordId)}
					onvervolgvraag={(vraag) => void store.vraagStellen(vraag)}
					onfeedback={(turnId, score) => void store.geefFeedback(turnId, score)}
					onopnieuw={() => void store.opnieuwProberen()}
				/>
			</div>
		</div>
	{/if}
	<div class="measure">
		<form
			onsubmit={(e) => {
				e.preventDefault();
				void verstuur();
			}}
		>
			<label for="chat-invoer" class="sr-only">Je vraag</label>
			<textarea
				id="chat-invoer"
				bind:this={veld}
				bind:value={invoer}
				rows="2"
				placeholder={empty ? 'Stel een vraag over een Kamerdebat…' : 'Stel een nieuwe vraag…'}
				aria-describedby="chat-hint"
				onkeydown={bijToets}
			></textarea>
			<div class="controls">
				<button
					class="filter"
					class:enabled={store.heeftFilters}
					type="button"
					aria-haspopup="dialog"
					onclick={() => filters.showModal()}
					><Icon name="sliders" size={16} />Filters{store.heeftFilters
						? ' (' + filterSamenvatting().length + ')'
						: ''}</button
				>
				{#if store.heeftFilters}
					<span class="summary" title={filterSamenvatting().join(', ')}
						>{filterSamenvatting().join(' · ')}</span
					>
					<button type="button" aria-label="Filters wissen" onclick={() => store.wisFilters()}
						><Icon name="close" size={16} /></button
					>
				{/if}
				<button class="send" type="submit" disabled={!kanVersturen} aria-label="Vraag versturen"
					><Icon name="arrow" size={21} /></button
				>
			</div>
			<span id="chat-hint" class="sr-only"
				>Enter verstuurt, Shift+Enter maakt een nieuwe regel.</span
			>
		</form>
		{#if !store.filtersGeldig}<p class="mt-2 text-center text-xs text-danger" role="alert">
				De begindatum ligt na de einddatum. Pas de filters aan.
			</p>{/if}
		{#if empty}
			<ul aria-label="Voorbeeldvragen">
				{#each voorbeelden as vraag, i (vraag)}
					<li>
						<button
							class="example"
							disabled={!store.filtersGeldig}
							onclick={() => void store.vraagStellen(vraag)}
						>
							<Icon
								name={demo ? ((['house', 'people', 'shield'] as const)[i] ?? 'chat') : 'chat'}
							/>
							<span>{vraag}</span>
							<Icon name="use" size={16} />
						</button>
					</li>
				{/each}
			</ul>
		{/if}
	</div>
</section>
<dialog bind:this={filters} aria-label="Filters" closedby="any">
	<FilterPanel
		filters={store.filters}
		onzet={(veld, waarde) => store.zetFilter(veld, waarde)}
		onwis={() => store.wisFilters()}
	/>
	<button class="done" onclick={() => filters.close()}>Gereed</button>
</dialog>

<style>
	section {
		display: flex;
		flex-direction: column;
		flex: 1;
		min-height: 0;
		gap: 14px;
	}
	.empty {
		overflow: auto;
		gap: 28px;
		padding-block: 25px 6vh;
	}
	.opening {
		margin-top: auto;
		text-align: center;
		padding: 0 12px;
	}
	h2 {
		font: 500 clamp(33px, 3.8vw, 48px)/1.13 var(--font-serif);
		letter-spacing: -0.05em;
		color: #183a31;
	}
	.measure {
		width: min(696px, 100% - 48px);
		margin-inline: auto;
		overflow-wrap: anywhere;
	}
	.empty .measure {
		margin-bottom: auto;
	}
	.feed {
		overflow-y: auto;
		min-height: 0;
		flex: 1;
		padding: 20px 0 30px;
	}
	form {
		border: 1px solid #d5dcd7;
		background: white;
		box-shadow:
			0 2px 4px #18342b08,
			0 6px 24px #18342b0a;
		border-radius: 22px;
		padding: 17px 15px 13px;
		transition: border-color 0.15s;
	}
	form:focus-within {
		border-color: #7a998e;
		box-shadow:
			0 0 0 3px #174b3e0a,
			0 6px 24px #18342b0a;
	}
	form #chat-invoer {
		display: block;
		field-sizing: content;
		min-height: 42px;
		width: 100%;
		max-height: min(20dvh, 200px);
		resize: none;
		outline: 0;
		line-height: 1.55;
		padding: 0 5px;
		font-size: 16px;
		letter-spacing: -0.014em;
	}
	.empty #chat-invoer {
		min-height: 60px;
	}
	textarea::placeholder {
		color: #79837e;
	}
	.controls,
	.filter,
	.example {
		display: flex;
		align-items: center;
		gap: 9px;
	}
	.controls {
		margin-top: 7px;
	}
	.filter {
		flex: none;
		padding: 7px 12px;
		border-radius: 21px;
		border: 1px solid #dfe4e0;
		font-size: 13px;
		font-weight: 500;
		gap: 7px;
		color: #42524b;
	}
	.filter:hover,
	.enabled {
		background: #e8f0ec;
		color: var(--pine);
	}
	.summary {
		font-size: 12px;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.send {
		flex: none;
		margin-left: auto;
		border-radius: 50%;
		display: grid;
		place-items: center;
		background: var(--pine);
		color: white;
		height: 38px;
		width: 38px;
	}
	.send:disabled {
		background: #51776c;
	}
	.send:not(:disabled):hover,
	.done:hover {
		background: #0e342a;
	}
	ul {
		margin: 24px auto 0;
		width: min(100%, 560px);
	}
	li + li {
		border-top: 1px solid #ecf0ed;
	}
	.example {
		width: 100%;
		text-align: left;
		color: #526d62;
		font-size: 14px;
		letter-spacing: -0.01em;
		line-height: 1.45;
		gap: 14px;
		padding: 15px 10px;
	}
	.example span {
		flex: 1;
		color: #3d4d46;
	}
	.example:hover {
		background: var(--soft);
		border-radius: 10px;
	}
	dialog {
		margin: auto;
		padding: 17px;
		width: min(410px, 94vw);
		max-height: 92dvh;
		border-radius: 20px;
	}
	.done {
		background: var(--pine);
		color: white;
		padding: 10px 24px;
		width: 100%;
		border-radius: 12px;
		margin-top: 8px;
		font-weight: 500;
	}
	@media (max-width: 800px) {
		.measure {
			width: calc(100% - 32px);
		}
		.empty {
			gap: 22px;
			padding-bottom: 3vh;
		}
		h2 {
			font-size: clamp(24px, 7.6vw, 36px);
		}
		.example {
			font-size: 13px;
			gap: 10px;
			padding: 14px 5px;
		}
		ul {
			margin-top: 18px;
		}
		.empty #chat-invoer {
			min-height: 47px;
		}
		form {
			padding: 14px 12px 11px;
		}
	}
</style>
