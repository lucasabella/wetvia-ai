<script lang="ts">
	import Icon from './Icon.svelte';
	import type { Gesprek } from '../stores/chat.svelte';
	interface Props {
		gesprekken: Gesprek[];
		zoeken: boolean;
		actiefId: string;
		onkies: (id: string) => void;
		onverwijder: (id: string) => void;
	}
	let { gesprekken, zoeken, actiefId, onkies, onverwijder }: Props = $props();
</script>

<nav aria-label="Gesprekken">
	<h2>{zoeken ? 'Zoekresultaten' : 'Recente gesprekken'}</h2>
	{#if gesprekken.length === 0}
		<p>{zoeken ? 'Geen gesprekken gevonden.' : 'Je gesprekken verschijnen hier.'}</p>
	{:else}
		<ul>
			{#each gesprekken as gesprek (gesprek.id)}
				<li class:current={actiefId === gesprek.id}>
					<button
						class="title"
						title={gesprek.titel}
						aria-current={actiefId === gesprek.id ? 'true' : undefined}
						onclick={() => onkies(gesprek.id)}>{gesprek.titel}</button
					>
					<button
						class="remove"
						aria-label={'Verwijder gesprek: ' + gesprek.titel}
						onclick={() => onverwijder(gesprek.id)}><Icon name="trash" size={15} /></button
					>
				</li>
			{/each}
		</ul>
	{/if}
</nav>

<style>
	nav {
		flex: 1;
		min-height: 0;
		overflow: auto;
		padding: 3px;
	}
	h2 {
		font-size: 12px;
		font-weight: 550;
		color: #66736c;
		margin: 0 8px 10px;
	}
	p {
		color: #66736c;
		margin: 0 8px;
		font-size: 13px;
	}
	li {
		display: flex;
		align-items: center;
		border-radius: 9px;
		margin-bottom: 3px;
	}
	li:hover,
	.current {
		background: #e7ece8;
	}
	.title {
		flex: 1;
		min-width: 0;
		overflow: hidden;
		white-space: nowrap;
		text-overflow: ellipsis;
		text-align: left;
		padding: 10px 9px;
		font-size: 13px;
	}
	.remove {
		padding: 9px;
		color: #6b766e;
	}
	.remove:hover {
		color: #8e2c1f;
	}
	@media (hover: hover) {
		li:not(:hover, :focus-within) .remove {
			opacity: 0;
		}
	}
</style>
