<script lang="ts">
	import '../app.css';

	let { children } = $props();
</script>

<svelte:head>
	<meta
		name="description"
		content="Kamerchat: stel vragen over wat er in de Tweede Kamer is gezegd. Elk antwoord verwijst naar spreker, fractie, datum en het officiële verslag."
	/>
</svelte:head>

{@render children?.()}
