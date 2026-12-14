<script lang="ts">
  import { onMount } from "svelte";
  import { filterBills, date, today, type Provider, type Bill } from "./desk";
  import Link from "./link.svelte";
  let {
    provider,
    day,
    initial,
  }: { provider: Provider; day: string; initial: string } = $props();
  let rows = $state.raw<Bill[]>([]);
  let term = $state(""),
    since = $state(""),
    until = $state(""),
    asof = $state("");
  let only = $state(false),
    loading = $state(false),
    error = $state(false),
    live = $state(false);
  let offset = $state(0);
  const filtered = $derived(filterBills(rows, term, only, since, until));
  async function load(refresh: boolean) {
    loading = true;
    error = false;
    const stamp = refresh ? today() : day;
    try {
      const result = await provider.bills(stamp, refresh);
      if (
        refresh &&
        stamp.startsWith(day.slice(0, 4)) &&
        result.length === 0 &&
        rows.length
      )
        throw Error("Leeg");
      rows = result;
      asof = stamp;
      offset = 0;
      live = refresh;
      since = "";
      until = "";
    } catch {
      error = true;
    } finally {
      loading = false;
    }
  }
  onMount(() => {
    term = initial;
    if (provider.offline) void load(false);
  });
</script>

<section class="box">
  <div class="row">
    <h2>Ontvangen wetsvoorstellen</h2>
    <button class="primary" disabled={loading} onclick={() => load(true)}
      >{loading ? "Ophalen…" : "Actualiseer via Tweede Kamer"}</button
    >
  </div>
  <p>
    Haal de registraties van dit kalenderjaar op via internet. Je zoekwoorden
    blijven hier. Ontvangst zegt niets over aanneming of inwerkingtreding.
  </p>
  {#if error}<p role="alert">
      Ophalen mislukt of onvolledig. {asof
        ? "De eerdere lijst blijft staan."
        : "Probeer het later opnieuw."}
    </p>{/if}
  {#if asof}
    <div class="tag">
      {live ? "Online opgehaald" : "Meegeleverd"} · 1 jan t/m {date(asof)} · {rows.length}
      registraties
    </div>
    {#if live && provider.offline}<button
        class="sub"
        disabled={loading}
        onclick={() => load(false)}>Terug naar download</button
      >{/if}
    <div class="filters">
      <label
        >Onderwerp of dossier<input
          placeholder="Bijv. wonen of 36991"
          type="search"
          bind:value={term}
          oninput={() => (offset = 0)}
        /></label
      >
      <label
        >Vanaf<input
          type="date"
          bind:value={since}
          onchange={() => (offset = 0)}
        /></label
      >
      <label
        >Tot en met<input
          type="date"
          bind:value={until}
          onchange={() => (offset = 0)}
        /></label
      >
    </div>
    <div class="row">
      <label class="check"
        ><input
          type="checkbox"
          bind:checked={only}
          onchange={() => (offset = 0)}
        />Alleen initiatiefvoorstellen</label
      ><strong>{filtered.length} resultaten</strong>
    </div>
    {#each filtered.slice(offset, offset + 8) as bill (bill.documentnummer)}
      <article class="step">
        <small
          >{date(bill.ontvangen)} · {bill.documentnummer}
          {bill.dossiernummer ? " · " + bill.dossiernummer : ""}</small
        >
        <h3>{bill.titel}</h3>
        <div class="row">
          <span class="tag"
            >{bill.soort.includes("initiatief")
              ? "Initiatiefvoorstel"
              : "Voorstel van wet"}</span
          ><Link url={bill.document} text="Open document" /><Link
            url={bill.registratie}
            text="Registratie"
          />
        </div>
      </article>
    {:else}<p>
        Geen registraties binnen deze selectie. Controleer je filters.
      </p>{/each}
    {#if filtered.length > 8}<div class="row">
        <button disabled={offset === 0} onclick={() => (offset -= 8)}
          >Vorige</button
        ><span
          >{offset + 1}–{Math.min(offset + 8, filtered.length)} van {filtered.length}</span
        ><button
          disabled={offset + 8 >= filtered.length}
          onclick={() => (offset += 8)}>Volgende</button
        >
      </div>{/if}
  {/if}
  <Link
    url="https://www.tweedekamer.nl/kamerstukken/wetsvoorstellen"
    text="Naar alle wetsvoorstellen bij de Tweede Kamer"
  />
</section>
