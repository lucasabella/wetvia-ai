<script lang="ts">
	const windows = [39, 47, 55, 63, 71, 166, 174, 182, 190, 198];
</script>

<!-- De Ridderzaal, getekend voor het lege gesprek. -->
<svg
	class="skyline"
	aria-hidden="true"
	viewBox="0 0 240 86"
	fill="none"
	stroke="currentColor"
	stroke-width="1.25"
	stroke-linecap="round"
	stroke-linejoin="round"
>
	<path
		d="M5 73h228m-203 4h53m10 0h29m10 0h76M57 81h43m15 0h57M39 25q5 0 7 4 1-4 6-5m117-7q4 0 6 3 1-3 5-4m-23 8q3 0 4 3 2-4 6-3"
	/>
	<path fill="#dbe5df" d="M31 57l7-12h47v12zm124-12h47l7 12h-54z" />
	<path d="M34 73V57h50m72 0h50v16M37 59h45m76 0h45m-162-14v-5h4v5m147 0v-5h4v5" />
	{#each windows as x (x)}
		<path d={`M${x} 71v-8h3v8m-3-5h3`} />
	{/each}
	{#each [0, 1] as flip (flip)}
		<g transform={flip ? 'translate(240 0) scale(-1 1)' : ''}>
			<path
				d="M25 73v-7m0 1-4-5m4 3 4-6m-5 9c-9 1-11-8-7-11-1-3 2-7 5-7 4-5 10 0 9 5 6 3 4 13-6 13"
			/>
			<path fill="#e0e9e3" d="M78 40l8-26 8 26zm8-26 3 26" />
			<path
				d="M86 10v4m-6 59V42h12v31m-14-33h16m-14 13h12m-12 2h12m-9-5v-5m3 5v-5m3 5v-5m-6 25V59l2-2 2 2v11m-2-11v11m7-24 28-29"
			/>
			<path
				d="M94 41h3v-4h3v-3h3v-4h4v-4h3v-4h4v-4h4v-4h2M96 70V56l2-3 2 3v14m-2-14v14m5 0V55m-9-5h10M76 46H48m6 3v5h5v-5l-2.5-2zm12 0v5h5v-5l-2.5-2z"
			/>
		</g>
	{/each}
	<path
		d="M120 15V2q5 0 9 3t9 1q-3 5-9 3t-9-2M105 73V60l15-9 15 9v13m-30-10 15-9 15 9m-24 10v-8q9-14 18 0v8m-14 0V63m5-2v12m5-10v10"
	/>
	<circle cx="120" cy="40" r="8" /><circle cx="120" cy="40" r="5.6" /><path
		d="M120 34v12m-6-6h12m-10-4 8 8m-8 0 8-8M120 24v4"
	/>
</svg>

<style>
	.skyline {
		width: clamp(152px, 23vh, 208px);
		margin: 0 auto 18px;
		color: var(--pine);
	}
</style>
