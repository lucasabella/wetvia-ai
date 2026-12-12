<script lang="ts">
	const paths = {
		panel: 'M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM9 4v16',
		pen: 'M12 4H6a3 3 0 0 0-3 3v11a3 3 0 0 0 3 3h11a3 3 0 0 0 3-3v-6 M10 14l.7-3L19 2.7a2 2 0 1 1 2.8 2.8L13.5 14l-3.5.7Z',
		search: 'M17.5 10.5a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM16 16l5 5',
		arrow: 'M12 20V4m-7 7 7-7 7 7',
		exit: 'M20 12H4m7-7-7 7 7 7',
		use: 'M5 19 18 6M6 6h12v12',
		close: 'M6 6l12 12M6 18 18 6',
		sliders:
			'M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0ZM18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0Z',
		info: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 11v5m0-9v.5',
		book: 'M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14',
		house: 'M3 10 12 3l9 7v9a2 2 0 0 1-2 2h-5v-8h-4v8H5a2 2 0 0 1-2-2Z',
		people: 'M12 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM1 20q0-5 7-5t7 5M16 4q6 4 0 8M18 15q5 1 5 5',
		shield: 'M12 2q4 3 9 4-.3 12-9 16Q3 18 3 6q5-1 9-4Zm-4 10 3 3 5-6',
		chat: 'M21 11.5a9 9 0 0 1-13 8L3 21l1.5-5A9 9 0 1 1 21 11.5Z',
		chamber: 'M2 9 12 3l10 6H2Zm2 9h16M2 21h20M6 12v4m4-4v4m4-4v4m4-4v4',
		trash: 'M3 6h18m-12 0V3h6v3m-10 0 1.5 15h11L19 6M10 10v7m4-7v7'
	};
	let { name, size = 18 }: { name: keyof typeof paths; size?: number } = $props();
</script>

<svg
	aria-hidden="true"
	width={size}
	height={size}
	viewBox="0 0 24 24"
	fill="none"
	stroke="currentColor"
	stroke-width="1.7"
	stroke-linecap="round"
	stroke-linejoin="round"
	style="flex:none"><path d={paths[name]} /></svg
>
