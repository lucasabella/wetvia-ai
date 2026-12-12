<script lang="ts">
	import { resolve } from '$app/paths';
	import { onMount, tick } from 'svelte';
	import ChatPanel from './components/ChatPanel.svelte';
	import ConversationList from './components/ConversationList.svelte';
	import SourcesPanel from './components/SourcesPanel.svelte';
	import Icon from './components/Icon.svelte';
	import Disclaimer from './components/Disclaimer.svelte';
	import { ChatStore } from './stores/chat.svelte';
	import { demo } from './api/client';
	let { home = false }: { home?: boolean } = $props();
	const chat = new ChatStore();
	let collapsed = $state(false);
	let mobile = $state(false);
	let drawer: HTMLDialogElement;
	let about: HTMLDialogElement;
	let search: HTMLInputElement;
	let term = $state('');
	const matches = $derived(
		chat.gesprekken.filter((g) => g.titel.toLowerCase().includes(term.trim().toLowerCase()))
	);
	onMount(() => {
		chat.initialiseer();
		const narrow = window.matchMedia('(max-width: 800px)');
		function resize() {
			mobile = narrow.matches;
			drawer.close();
		}
		resize();
		narrow.addEventListener('change', resize);
		return () => {
			chat.stop();
			narrow.removeEventListener('change', resize);
		};
	});
	function openList() {
		if (mobile) drawer.showModal();
		else collapsed = false;
	}
	async function shortcut(e: KeyboardEvent) {
		if (
			(e.metaKey || e.ctrlKey) &&
			e.key.toLowerCase() === 'k' &&
			!document.querySelector('dialog[open]')
		) {
			e.preventDefault();
			openList();
			await tick();
			search.focus();
		}
	}
	async function select(id?: string) {
		if (id) chat.kiesGesprek(id);
		else chat.nieuwGesprek();
		term = '';
		drawer.close();
		await tick();
		document.getElementById('chat-invoer')?.focus();
	}
</script>

<svelte:head><title>Kamerchat — wat is er in de Tweede Kamer gezegd?</title></svelte:head>
<svelte:window onkeydown={shortcut} />

{#snippet sidebar()}
	<div class="rail">
		<div class="rail-head">
			<div class="wordmark"><span><Icon name="chamber" size={21} /></span>Kamerchat</div>
			<button
				class="tool"
				aria-label="Gesprekken inklappen"
				onclick={() => (mobile ? drawer.close() : (collapsed = true))}
				><Icon name={mobile ? 'close' : 'panel'} /></button
			>
		</div>
		<button class="action compose" onclick={() => select()}><Icon name="pen" />Nieuw gesprek</button
		>
		<label class="action rail-search"
			><Icon name="search" /><input
				type="search"
				aria-label="Gesprekken zoeken"
				placeholder="Zoek gesprek"
				bind:value={term}
				bind:this={search}
			/>{#if !term && !mobile}<kbd>Ctrl K</kbd>{/if}</label
		>
		<ConversationList
			gesprekken={matches}
			zoeken={!!term.trim()}
			actiefId={chat.actiefGesprekId}
			onkies={select}
			onverwijder={(id) => chat.verwijderGesprek(id)}
		/>
		<div class="bottom">
			<button class="action" onclick={() => about.showModal()}
				><Icon name="info" />Over Kamerchat</button
			>
			{#if home}<a class="action" href={resolve('/')}><Icon name="exit" />Terug naar Wetvia</a>{/if}
		</div>
	</div>
{/snippet}

<div class="kamer">
	<a href="#chat-invoer" class="sr-only focus:not-sr-only">Naar de vraag</a>
	{#if !collapsed && !mobile}<aside aria-label="Gesprekken">{@render sidebar()}</aside>{/if}
	<dialog class="drawer" bind:this={drawer} aria-label="Gesprekken" closedby="any">
		{#if mobile}{@render sidebar()}{/if}
	</dialog>
	<main id="inhoud">
		<header>
			{#if mobile || collapsed}
				<button class="tool" aria-label="Gesprekken openen" onclick={openList}
					><Icon name="panel" size={20} /></button
				>
			{/if}
			<h1 class:sr-only={!collapsed && !mobile}>Kamerchat</h1>
			<div class="spacer"></div>
			{#if demo}<button class="mode" onclick={() => about.showModal()}
					>Demo <Icon name="info" size={15} /></button
				>{/if}
			{#if mobile || collapsed}<button
					class="tool"
					aria-label="Nieuw gesprek"
					onclick={() => select()}><Icon name="pen" size={20} /></button
				>{/if}
		</header>
		{#key chat.actiefGesprekId}<ChatPanel store={chat} />{/key}
		<footer>
			{#if demo}Zoekt in 18 fragmenten uit twee vergaderingen. <button
					onclick={() => about.showModal()}>Meer informatie</button
				>{:else}<Disclaimer />{/if}
		</footer>
	</main>
	<SourcesPanel
		antwoord={chat.actiefAntwoord}
		actieveBronId={chat.actieveBronId}
		open={chat.bronnenOpen}
		onklap={(open) => chat.zetBronnenOpen(open)}
	/>
	<dialog class="about" bind:this={about} aria-labelledby="about-title" closedby="any">
		<header>
			<h2 id="about-title">Over Kamerchat</h2>
			<button class="tool" aria-label="Sluiten" onclick={() => about.close()}
				><Icon name="close" /></button
			>
		</header>
		<p>
			Stel een vraag over een Kamerdebat. Klik op een bronnummer om te zien wie aan het woord was en
			het officiële verslag te openen.
		</p>
		{#if demo}
			<p>
				Deze demo zoekt op woorden in 18 fragmenten van 19 december 2023 en 30 januari 2024. Elke
				vraag wordt apart doorzocht. Je leest de oorspronkelijke citaten, zonder taalmodel.
			</p>
			<p>Gesprekken en beoordelingen blijven in deze browser.</p>
		{:else}
			<p>
				Je vragen, gespreksgeschiedenis en filters gaan naar de Kamerchat-server. Een taalmodel
				formuleert het antwoord. Controleer altijd de bronnen.
			</p>
		{/if}
		<a href="https://opendata.tweedekamer.nl/" target="_blank" rel="noreferrer"
			>Tweede Kamer Open Data <Icon name="use" size={15} /></a
		>
	</dialog>
</div>

<style>
	.kamer {
		color-scheme: light;
		--pine: #174b3e;
		--ink-chat: #1c302c;
		--soft: #f4f6f4;
		--rule-chat: #e3e7e4;
		--muted: #626d68;
		--color-muted: var(--muted);
		--color-ink: var(--ink-chat);
		--color-line: var(--rule-chat);
		--color-line-strong: #c6cfca;
		--color-surface-2: var(--soft);
		--color-surface-3: #e7eeea;
		display: flex;
		height: 100dvh;
		background: #fff;
		color: var(--ink-chat);
		font-size: 14px;
		letter-spacing: -0.012em;
		overflow: hidden;
	}
	.kamer :global(button:not(:disabled)) {
		cursor: pointer;
	}
	.kamer :global(:focus-visible) {
		outline: 2px solid var(--pine);
		outline-offset: 2px;
	}
	.kamer :global(dialog) {
		color: inherit;
		background: white;
	}
	.kamer :global(dialog::backdrop) {
		background: #112e2740;
	}
	main {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
	}
	aside,
	.drawer {
		width: 264px;
		flex: none;
		border-right: 1px solid var(--rule-chat);
	}
	.drawer {
		height: 100dvh;
		max-height: none;
		max-width: 90vw;
		margin: 0;
	}
	.rail {
		height: 100%;
		display: flex;
		flex-direction: column;
		padding: 17px 14px 14px;
		background: var(--soft);
	}
	.rail-head,
	header,
	.wordmark,
	.action,
	.tool,
	.mode,
	.about a {
		display: flex;
		align-items: center;
		gap: 10px;
	}
	.rail-head {
		justify-content: space-between;
		margin: 0 0 30px 6px;
	}
	.wordmark,
	h1 {
		font-size: 18px;
		font-weight: 600;
		letter-spacing: -0.045em;
	}
	.wordmark span {
		background: var(--pine);
		color: white;
		display: grid;
		place-items: center;
		width: 32px;
		height: 32px;
		border-radius: 10px;
	}
	.action {
		border-radius: 10px;
		min-height: 42px;
		width: 100%;
		padding: 0 12px;
		gap: 12px;
		font-weight: 500;
		letter-spacing: -0.015em;
	}
	.tool {
		width: 35px;
		height: 35px;
		justify-content: center;
		border-radius: 8px;
		color: #51605b;
	}
	.action:hover,
	.tool:hover {
		background: #e8ede9;
	}
	.compose {
		background: #e2ebe6;
		color: var(--pine);
	}
	.compose:hover {
		background: #d6e4dc;
	}
	.rail-search {
		margin: 5px 0 26px;
		color: #52615a;
		gap: 10px;
		cursor: text;
	}
	.rail-search input {
		width: 100%;
		min-width: 0;
		outline: none;
	}
	.rail-search:focus-within {
		box-shadow: 0 0 0 1px #98aaa2;
		background: white;
	}
	.rail-search input::placeholder {
		color: inherit;
	}
	kbd {
		font-family: inherit;
		font-size: 11px;
		border: 1px solid #dadedb;
		border-radius: 5px;
		flex: none;
		padding: 1px 5px;
		color: #63716c;
	}
	.bottom {
		border-top: 1px solid #dde4de;
		padding-top: 10px;
		margin-top: 12px;
	}
	header {
		height: 68px;
		flex: none;
		padding: 0 26px;
	}
	.spacer {
		flex: 1;
	}
	.mode {
		font-size: 13px;
		color: #5a6963;
		gap: 7px;
		padding: 8px;
	}
	.mode:hover {
		color: var(--pine);
		text-decoration: underline;
	}
	footer {
		color: var(--muted);
		font-size: 12px;
		text-align: center;
		padding: 14px 18px 20px;
		line-height: 1.55;
	}
	footer button {
		text-decoration: underline;
		text-underline-offset: 3px;
		margin-left: 4px;
	}
	.about {
		width: min(420px, 92vw);
		margin: auto;
		border-radius: 20px;
		padding: 24px;
	}
	.about header {
		justify-content: space-between;
		height: auto;
		padding: 0;
	}
	h2 {
		font-size: 19px;
		font-weight: 600;
	}
	.about p,
	.about a {
		line-height: 1.6;
		margin-top: 14px;
	}
	.about a {
		color: var(--pine);
		font-weight: 550;
	}
	@media (max-width: 800px) {
		header {
			height: 58px;
			padding: 0 10px;
			gap: 6px;
			border-bottom: 1px solid var(--rule-chat);
		}
		h1 {
			font-size: 17px;
		}
		footer {
			font-size: 11px;
			padding: 10px 24px max(12px, env(safe-area-inset-bottom));
		}
	}
</style>
