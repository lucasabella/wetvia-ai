<script lang="ts">
	/**
	 * Lijst met bewaarde gesprekken. De titel is de eerste vraag; de nieuwste
	 * staat bovenaan. Gesprekken leven in localStorage, niet op de server.
	 */
	import { formatteerDatumKort } from '$lib/format';
	import type { Gesprek } from '$lib/stores/chat.svelte';

	interface Props {
		gesprekken: Gesprek[];
		actiefId: string;
		onnieuw: () => void;
		onkies: (id: string) => void;
		onverwijder: (id: string) => void;
	}

	let { gesprekken, actiefId, onnieuw, onkies, onverwijder }: Props = $props();
</script>

<nav aria-labelledby="gesprekken-kop" class="rounded-lg border border-line bg-surface">
	<div class="flex items-center justify-between gap-2 border-b border-line px-3 py-2">
		<h2 id="gesprekken-kop" class="text-sm font-semibold">Gesprekken</h2>
		<button
			type="button"
			class="rounded-md border border-line-strong px-2 py-1 text-xs font-medium hover:bg-surface-3"
			onclick={onnieuw}
		>
			Nieuw gesprek
		</button>
	</div>

	<div class="p-2">
		{#if gesprekken.length === 0}
			<p class="px-1 py-2 text-sm text-muted">
				Nog geen gesprekken. Je eerste vraag komt hier te staan, ook na een herlaadbeurt.
			</p>
		{:else}
			<ul class="space-y-1">
				{#each gesprekken as gesprek (gesprek.id)}
					<li class="flex items-start gap-1">
						<button
							type="button"
							class="min-w-0 flex-1 rounded-md px-2 py-1 text-left hover:bg-surface-3 {gesprek.id ===
							actiefId
								? 'bg-surface-3'
								: ''}"
							aria-current={gesprek.id === actiefId ? 'true' : undefined}
							onclick={() => onkies(gesprek.id)}
						>
							<span class="line-clamp-2 block text-sm">{gesprek.titel}</span>
							{#if gesprek.bijgewerkt !== ''}
								<span class="mt-0.5 block text-xs text-muted">
									{formatteerDatumKort(gesprek.bijgewerkt)}
								</span>
							{/if}
						</button>
						<button
							type="button"
							class="mt-0.5 shrink-0 rounded-md border border-transparent px-1.5 py-0.5 text-sm text-muted hover:border-line-strong hover:bg-surface-3 hover:text-ink"
							aria-label="Verwijder gesprek: {gesprek.titel}"
							onclick={() => onverwijder(gesprek.id)}
						>
							<span aria-hidden="true">×</span>
						</button>
					</li>
				{/each}
			</ul>
		{/if}
	</div>
</nav>
