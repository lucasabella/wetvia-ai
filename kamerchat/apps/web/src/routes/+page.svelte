<script lang="ts">
	/**
	 * Eén pagina met drie kolommen: gesprekken en filters, de chat en de bronnen.
	 * Op mobiel staan de kolommen onder elkaar; het bronnenpaneel klapt daar open
	 * onder het antwoord en de gesprekkenlijst is inklapbaar.
	 */
	import { onMount } from 'svelte';
	import ChatPanel from '$lib/components/ChatPanel.svelte';
	import ConversationList from '$lib/components/ConversationList.svelte';
	import FilterPanel from '$lib/components/FilterPanel.svelte';
	import SourcesPanel from '$lib/components/SourcesPanel.svelte';
	import { ChatStore } from '$lib/stores/chat.svelte';

	const chat = new ChatStore();
	let linksOpen = $state(false);

	onMount(() => {
		chat.initialiseer();
		return () => chat.stop();
	});

	const actiefAntwoord = $derived(chat.actiefAntwoord);
</script>

<svelte:head>
	<title>Kamerchat — wat is er in de Tweede Kamer gezegd?</title>
</svelte:head>

<div
	class="grid gap-3 lg:h-full lg:min-h-0 lg:grid-cols-[minmax(14rem,17rem)_minmax(0,1fr)_minmax(17rem,22rem)]"
>
	<aside aria-label="Gesprekken en filters" class="lg:min-h-0 lg:overflow-y-auto lg:pr-1">
		<button
			type="button"
			class="flex w-full items-baseline justify-between gap-2 rounded-lg border border-line bg-surface px-3 py-2 text-left text-sm font-medium lg:hidden"
			aria-expanded={linksOpen}
			aria-controls="gesprekken-filters"
			onclick={() => (linksOpen = !linksOpen)}
		>
			Gesprekken en filters
			<span class="text-xs font-normal text-muted">{linksOpen ? 'verbergen' : 'tonen'}</span>
		</button>

		<div
			id="gesprekken-filters"
			class="mt-2 space-y-3 lg:mt-0 {linksOpen ? 'block' : 'hidden'} lg:block"
		>
			<ConversationList
				gesprekken={chat.gesprekken}
				actiefId={chat.actiefGesprekId}
				onnieuw={() => chat.nieuwGesprek()}
				onkies={(id) => chat.kiesGesprek(id)}
				onverwijder={(id) => chat.verwijderGesprek(id)}
			/>
			<FilterPanel
				filters={chat.filters}
				onzet={(veld, waarde) => chat.zetFilter(veld, waarde)}
				onwis={() => chat.wisFilters()}
			/>
		</div>
	</aside>

	<ChatPanel store={chat} />

	<SourcesPanel
		antwoord={actiefAntwoord}
		actieveBronId={chat.actieveBronId}
		open={chat.bronnenOpen}
		onklap={(open) => chat.zetBronnenOpen(open)}
	/>
</div>
