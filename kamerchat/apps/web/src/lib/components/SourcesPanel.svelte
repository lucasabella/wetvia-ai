<script lang="ts">
	import Icon from './Icon.svelte';
	import { tick } from 'svelte';
	import SourceCard from './SourceCard.svelte';
	import { formatteerAantal } from '../format';
	import { citatenPerBron, uniekeBronnen } from '../sources';
	import type { AnswerTurn } from '../stores/chat.svelte';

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

	let panel: HTMLDialogElement;
	$effect(() => {
		if (open) {
			panel.showModal();
			const id = actieveBronId;
			panel.scrollTop = 0;
			if (id)
				void tick().then(() => {
					const card = document.getElementById('bron-' + antwoord?.id + '-' + id);
					card?.focus({ preventScroll: true });
					card?.scrollIntoView({ block: 'start' });
				});
		} else panel.close();
	});
</script>

<dialog
	bind:this={panel}
	closedby="any"
	aria-labelledby="bronnen-kop"
	onclose={() => onklap(false)}
>
	<header>
		<h2 id="bronnen-kop">Bronnen ({formatteerAantal(bronnen.length)})</h2>
		<button aria-label="Bronnen sluiten" onclick={() => panel.close()}
			><Icon name="close" size={21} /></button
		>
	</header>
	{#if open && antwoord}
		<ul class="space-y-4 p-5">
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
</dialog>

<style>
	dialog {
		margin: 0 0 0 auto;
		width: min(460px, 100%);
		height: 100dvh;
		max-height: none;
		max-width: none;
		overflow: auto;
		overscroll-behavior: contain;
	}
	header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		font-size: 18px;
		font-weight: 600;
		position: sticky;
		top: 0;
		background: #fff;
		border-bottom: 1px solid var(--rule-chat);
		padding: 16px 21px;
	}
	button {
		padding: 6px;
		border-radius: 8px;
	}
	button:hover {
		background: var(--soft);
	}
	@media (max-width: 650px) {
		dialog {
			height: 83dvh;
			margin-top: auto;
			border-radius: 20px 20px 0 0;
		}
	}
</style>
