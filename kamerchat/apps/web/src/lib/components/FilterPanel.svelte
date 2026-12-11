<script lang="ts">
	/**
	 * Filterpaneel: periode (van/tot), fractie en spreker.
	 *
	 * De spreker is een combobox met suggesties uit `/api/sprekers`: pijltjes
	 * kiezen, Enter bevestigt, Escape sluit. De fractielijst komt uit dezelfde
	 * endpoint en dient alleen als `datalist`-aanvulling; vrije invoer mag ook.
	 */
	import { beschrijfFout, zoekSprekers } from '$lib/api/client';
	import { formatteerAantal, fractieLabel } from '$lib/format';
	import type { Filters, SpeakerSuggestion } from '$lib/types';

	interface Props {
		filters: Filters;
		onzet: (veld: keyof Filters, waarde: string) => void;
		onwis: () => void;
	}

	let { filters, onzet, onwis }: Props = $props();

	let fracties = $state<string[]>([]);
	let suggesties = $state<SpeakerSuggestion[]>([]);
	let suggestiesOpen = $state(false);
	let actieveIndex = $state(-1);
	let suggestiesBezig = $state(false);
	let suggestiesFout = $state<string | null>(null);

	const heeftFilters = $derived(Object.keys(filters).length > 0);
	const zoekterm = $derived((filters.spreker ?? '').trim());
	const periodeOnjuist = $derived(
		filters.van !== undefined &&
			filters.tot !== undefined &&
			filters.van !== '' &&
			filters.tot !== '' &&
			filters.van > filters.tot
	);
	const toonLijst = $derived(
		suggestiesOpen && (suggesties.length > 0 || suggestiesBezig || suggestiesFout !== null)
	);

	// Fracties één keer ophalen; de endpoint levert naam, fractie en aantal.
	$effect(() => {
		const controller = new AbortController();
		void (async () => {
			try {
				const antwoord = await zoekSprekers('', controller.signal);
				if (controller.signal.aborted) return;
				const uniek: string[] = [];
				for (const spreker of antwoord.sprekers) {
					const fractie = spreker.fractie.trim();
					if (fractie !== '' && !uniek.includes(fractie)) uniek.push(fractie);
				}
				fracties = uniek.sort((a, b) => a.localeCompare(b, 'nl'));
			} catch {
				// Zonder fractielijst werkt het filter nog steeds (vrije invoer).
			}
		})();
		return () => controller.abort();
	});

	// Suggesties met een korte vertraging, zodat niet elke toetsaanslag een verzoek doet.
	$effect(() => {
		if (!suggestiesOpen || zoekterm.length < 2) {
			suggesties = [];
			actieveIndex = -1;
			return;
		}

		const controller = new AbortController();
		const timer = setTimeout(() => {
			void (async () => {
				suggestiesBezig = true;
				suggestiesFout = null;
				try {
					const antwoord = await zoekSprekers(zoekterm, controller.signal);
					if (controller.signal.aborted) return;
					suggesties = antwoord.sprekers.slice(0, 8);
					actieveIndex = -1;
				} catch (error) {
					if (controller.signal.aborted) return;
					suggesties = [];
					suggestiesFout = beschrijfFout(error);
				} finally {
					if (!controller.signal.aborted) suggestiesBezig = false;
				}
			})();
		}, 250);

		return () => {
			clearTimeout(timer);
			controller.abort();
		};
	});

	function kiesSpreker(spreker: SpeakerSuggestion): void {
		onzet('spreker', spreker.naam);
		suggestiesOpen = false;
		actieveIndex = -1;
	}

	function bijToets(event: KeyboardEvent): void {
		if (event.key === 'ArrowDown') {
			event.preventDefault();
			if (suggesties.length === 0) {
				suggestiesOpen = true;
				return;
			}
			suggestiesOpen = true;
			actieveIndex = (actieveIndex + 1) % suggesties.length;
			return;
		}

		if (event.key === 'ArrowUp') {
			event.preventDefault();
			if (suggesties.length === 0) return;
			actieveIndex = actieveIndex <= 0 ? suggesties.length - 1 : actieveIndex - 1;
			return;
		}

		if (event.key === 'Enter') {
			const gekozen = actieveIndex >= 0 ? suggesties[actieveIndex] : undefined;
			if (gekozen !== undefined) {
				event.preventDefault();
				kiesSpreker(gekozen);
			}
			return;
		}

		if (event.key === 'Escape' && suggestiesOpen) {
			event.preventDefault();
			suggestiesOpen = false;
			actieveIndex = -1;
		}
	}

	function sluitBijFocusverlies(event: FocusEvent & { currentTarget: HTMLDivElement }): void {
		const volgende = event.relatedTarget;
		if (volgende instanceof Node && event.currentTarget.contains(volgende)) return;
		suggestiesOpen = false;
	}
</script>

<section aria-labelledby="filters-kop" class="rounded-lg border border-line bg-surface">
	<div class="flex items-center justify-between gap-2 border-b border-line px-3 py-2">
		<h2 id="filters-kop" class="text-sm font-semibold">Filters</h2>
		<button
			type="button"
			class="text-xs text-ink underline underline-offset-2 hover:no-underline disabled:text-muted disabled:no-underline"
			disabled={!heeftFilters}
			onclick={onwis}
		>
			Alles wissen
		</button>
	</div>

	<div class="space-y-3 p-3">
		<p class="text-xs text-muted">
			Beperk de zoekruimte. Zonder filters doorzoekt Kamerchat alle geïndexeerde verslagen.
		</p>

		<fieldset>
			<legend class="text-xs font-semibold uppercase tracking-wide text-muted">Periode</legend>
			<div class="mt-1 grid grid-cols-2 gap-2">
				<div>
					<label for="filter-van" class="block text-xs text-muted">Van</label>
					<input
						id="filter-van"
						type="date"
						class="mt-0.5 w-full rounded-md border border-line-strong bg-surface px-2 py-1 text-sm"
						value={filters.van ?? ''}
						max={filters.tot}
						oninput={(event) => onzet('van', event.currentTarget.value)}
					/>
				</div>
				<div>
					<label for="filter-tot" class="block text-xs text-muted">Tot en met</label>
					<input
						id="filter-tot"
						type="date"
						class="mt-0.5 w-full rounded-md border border-line-strong bg-surface px-2 py-1 text-sm"
						value={filters.tot ?? ''}
						min={filters.van}
						oninput={(event) => onzet('tot', event.currentTarget.value)}
					/>
				</div>
			</div>
			{#if periodeOnjuist}
				<p class="mt-1 text-xs font-medium text-danger" role="alert">
					De begindatum ligt na de einddatum; er wordt niets verstuurd tot je dit herstelt.
				</p>
			{/if}
		</fieldset>

		<div>
			<label for="filter-fractie" class="block text-sm font-medium">Fractie</label>
			<input
				id="filter-fractie"
				type="text"
				list="fractie-opties"
				autocomplete="off"
				class="mt-1 w-full rounded-md border border-line-strong bg-surface px-2 py-1 text-sm placeholder:text-muted"
				placeholder="Bijv. PVV of D66"
				value={filters.fractie ?? ''}
				aria-describedby="filter-fractie-hint"
				oninput={(event) => onzet('fractie', event.currentTarget.value)}
			/>
			<datalist id="fractie-opties">
				{#each fracties as fractie (fractie)}
					<option value={fractie}></option>
				{/each}
			</datalist>
			<p id="filter-fractie-hint" class="mt-1 text-xs text-muted">
				Fractieafkorting zoals die in het verslag staat.
			</p>
		</div>

		<div class="relative" onfocusout={sluitBijFocusverlies}>
			<label for="filter-spreker" class="block text-sm font-medium">Spreker</label>
			<input
				id="filter-spreker"
				type="text"
				role="combobox"
				autocomplete="off"
				aria-autocomplete="list"
				aria-expanded={toonLijst}
				aria-controls="spreker-suggesties"
				aria-activedescendant={actieveIndex >= 0 ? `spreker-suggestie-${actieveIndex}` : undefined}
				aria-describedby="filter-spreker-hint"
				class="mt-1 w-full rounded-md border border-line-strong bg-surface px-2 py-1 text-sm placeholder:text-muted"
				placeholder="Naam van een spreker"
				value={filters.spreker ?? ''}
				onfocus={() => (suggestiesOpen = true)}
				oninput={(event) => {
					suggestiesOpen = true;
					onzet('spreker', event.currentTarget.value);
				}}
				onkeydown={bijToets}
			/>
			<p id="filter-spreker-hint" class="mt-1 text-xs text-muted">
				Typ minstens twee letters voor suggesties.
			</p>

			{#if toonLijst}
				<div
					class="absolute z-10 mt-1 max-h-64 w-full overflow-y-auto rounded-md border border-line bg-surface shadow-lg"
				>
					{#if suggestiesBezig}
						<p class="px-2 py-1 text-xs text-muted" role="status">Bezig met zoeken…</p>
					{/if}
					{#if suggestiesFout !== null}
						<p class="px-2 py-1 text-xs text-danger">{suggestiesFout}</p>
					{/if}
					{#if suggesties.length > 0}
						<ul id="spreker-suggesties" role="listbox" aria-label="Sprekersuggesties">
							{#each suggesties as spreker, index (`${spreker.naam}-${spreker.fractie}`)}
								<li role="presentation">
									<button
										type="button"
										role="option"
										aria-selected={index === actieveIndex}
										tabindex="-1"
										class="flex w-full items-baseline justify-between gap-2 px-2 py-1 text-left text-sm hover:bg-surface-3 aria-selected:bg-surface-3"
										onclick={() => kiesSpreker(spreker)}
									>
										<span>{spreker.naam}</span>
										<span class="text-xs text-muted">
											{fractieLabel(spreker.fractie)} · {formatteerAantal(spreker.aantal)}
										</span>
									</button>
								</li>
							{/each}
						</ul>
					{/if}
				</div>
			{/if}
		</div>
	</div>
</section>
