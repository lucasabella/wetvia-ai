import adapter from '@sveltejs/adapter-node';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/**
 * SvelteKit-configuratie. De app wordt als Node-server gebouwd omdat de
 * basis-URL van de API via `PUBLIC_API_BASE` pas bij het starten bekend hoeft te zijn.
 *
 * @type {import('@sveltejs/kit').Config}
 */
const config = {
	preprocess: vitePreprocess(),
	kit: {
		adapter: adapter()
	}
};

export default config;
