<script lang="ts">
	/**
	 * Permanente AI-disclaimer in de footer, plus een kleine waarschuwing als de
	 * healthcheck `degraded` meldt. De healthcheck mag de UI nooit ophouden: bij
	 * een fout tonen we alleen dat de status onbekend is.
	 */
	import { onMount } from 'svelte';
	import { beschrijfFout, haalHealth } from '$lib/api/client';
	import type { HealthResponse } from '$lib/types';

	let health = $state<HealthResponse | null>(null);
	let healthFout = $state<string | null>(null);

	onMount(() => {
		const controller = new AbortController();
		void (async () => {
			try {
				health = await haalHealth(controller.signal);
			} catch (error) {
				if (!controller.signal.aborted) healthFout = beschrijfFout(error);
			}
		})();
		return () => controller.abort();
	});

	const problemen = $derived(
		health === null
			? []
			: [
					health.database.ok ? null : `database: ${health.database.detail}`,
					health.embeddings.ok ? null : `embeddings: ${health.embeddings.detail}`,
					health.llm.ok ? null : `taalmodel: ${health.llm.detail}`
				].filter((regel): regel is string => regel !== null)
	);
	const probleemTekst = $derived(problemen.length > 0 ? ` (${problemen.join('; ')})` : '');
</script>

<div class="space-y-1">
	<p class="text-xs leading-relaxed text-muted">
		Je praat met een AI-systeem. Antwoorden kunnen onvolledig of onjuist zijn. Citaten komen uit
		het verslag van de vergadering, niet uit de Handelingen; raadpleeg bij twijfel het officiële
		verslag via de link bij de bron.
	</p>

	{#if health?.status === 'degraded'}
		<p class="text-xs font-medium text-warning" role="status">
			Let op: de dienst is beperkt beschikbaar{probleemTekst}.
		</p>
	{:else if healthFout !== null}
		<p class="text-xs text-muted" role="status">
			De status van de dienst is onbekend (gezondheidscontrole niet bereikbaar).
		</p>
	{/if}

	<p class="text-xs text-muted">
		Bron: Tweede Kamer Open Data Portaal (CC0). Geen partijkleuren: de fractie is een label, geen
		oordeel.
	</p>
</div>
