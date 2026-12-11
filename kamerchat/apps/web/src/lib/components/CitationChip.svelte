<script lang="ts">
	/**
	 * Citaatchip: het nummer tussen blokhaken dat bij een punt hoort.
	 * Klikken opent de bijbehorende bronkaart in het bronnenpaneel.
	 */
	interface Props {
		/** Volgnummer van de bron in het antwoord (1-based). */
		nummer: number;
		/** Wat er in het paneel opengaat, voor schermlezers. */
		beschrijving: string;
		/** Staat deze bron nu open? */
		actief?: boolean;
		onactiveren: () => void;
	}

	let { nummer, beschrijving, actief = false, onactiveren }: Props = $props();
</script>

<button
	type="button"
	class="inline-flex h-6 min-w-6 items-center justify-center rounded border px-1 align-middle font-mono text-[0.7rem] leading-none transition-colors {actief
		? 'border-ink bg-ink text-white'
		: 'border-line-strong bg-surface text-ink hover:bg-surface-3'}"
	aria-label="Citaat {nummer}: {beschrijving}"
	aria-current={actief ? 'true' : undefined}
	onclick={onactiveren}
>
	<span aria-hidden="true">[{nummer}]</span>
</button>
