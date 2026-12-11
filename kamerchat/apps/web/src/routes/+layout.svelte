<script lang="ts">
	import '../app.css';
	import Disclaimer from '$lib/components/Disclaimer.svelte';

	let { children } = $props();
</script>

<svelte:head>
	<meta
		name="description"
		content="Kamerchat: stel vragen over wat er in de Tweede Kamer is gezegd. Elk antwoord verwijst naar spreker, fractie, datum en het officiële verslag."
	/>
</svelte:head>

<a
	href="#inhoud"
	class="sr-only-focusable rounded bg-ink px-3 py-2 text-sm font-medium text-white"
>
	Naar de inhoud
</a>

<div class="flex min-h-dvh flex-col lg:h-dvh lg:overflow-hidden">
	<header class="shrink-0 border-b border-line bg-surface">
		<div
			class="mx-auto flex w-full max-w-[104rem] flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-3 py-2 sm:px-4"
		>
			<div>
				<h1 class="text-lg font-semibold tracking-tight">Kamerchat</h1>
				<p class="text-sm text-muted">
					Vragen over wat er in de Tweede Kamer is gezegd, met spreker, datum en bron.
				</p>
			</div>
			<a
				href="#chat-invoer"
				class="text-sm text-ink underline underline-offset-2 hover:no-underline"
			>
				Naar de vraag
			</a>
		</div>
	</header>

	<main
		id="inhoud"
		tabindex="-1"
		class="mx-auto w-full max-w-[104rem] flex-1 px-3 py-3 sm:px-4 lg:min-h-0 lg:overflow-hidden"
	>
		{@render children?.()}
	</main>

	<footer class="shrink-0 border-t border-line bg-surface">
		<div class="mx-auto w-full max-w-[104rem] px-3 py-2 sm:px-4">
			<Disclaimer />
		</div>
	</footer>
</div>
