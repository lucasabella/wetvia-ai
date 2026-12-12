<script lang="ts">
  import { page } from "$app/state";
  import { resolve } from "$app/paths";
  import { rank, questions, passage, type Mode } from "$lib/dossier/research";
  import Search from "$lib/dossier/Search.svelte";
  import Questions from "$lib/dossier/Questions.svelte";
  import Source from "$lib/dossier/Source.svelte";
  import Live from "$lib/dossier/Live.svelte";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  import ArrowLeft from "@lucide/svelte/icons/arrow-left";
  import Link from "@lucide/svelte/icons/link";
  let q = $derived((page.url.searchParams.get("q") ?? "").trim().slice(0, 200));
  let guide = $derived(
    questions.find((item) => item.id === page.url.searchParams.get("vraag")),
  );
  let mode = $derived<Mode>(
    page.url.searchParams.has("letterlijk") ? "letterlijk" : "uitgebreid",
  );
  let hits = $derived(rank(q, mode));
  let related = $derived(
    questions.find((item) =>
      item.claims.some((c) => c.ids.includes(hits[0]?.p.id)),
    ),
  );
  let ids = $derived([...new Set(guide?.claims.flatMap((c) => c.ids) ?? [])]);
  let active = $derived(guide?.claims[0].ids[0] ?? "");
  let current = $derived(ids.includes(active) ? active : ids[0]);
  let source = $state<HTMLDivElement>();
  let copied = $state("");
  async function share() {
    try {
      await navigator.clipboard.writeText(location.href);
      copied = "Gekopieerd";
    } catch {
      copied = "Kopieer de adresbalk";
    }
    setTimeout(() => (copied = ""), 2200);
  }
  function select(id: string) {
    active = id;
    source?.focus({ preventScroll: true });
    source?.scrollIntoView({ block: "nearest" });
  }
</script>

<div class="sub">
  <div class="headrow">
    <a class="link" href={resolve("/dossier")}
      ><ArrowLeft size={16} /> Dossier</a
    >
    {#if guide}<button class="link" onclick={share}
        ><Link size={16} /> {copied || "Deel vraag"}</button
      >{/if}
  </div>
  {#if guide}
    <div class="split">
      <section>
        <span class="label">{guide.category} · Dossier 36 195</span>
        <h1>{guide.title}</h1>
        <p class="meta">Voorbeeldantwoord · Situatie op 1 juli 2024</p>
        {#each guide.claims as claim (claim.text)}
          <p class="claim">
            {claim.text}
            {#each claim.ids as id (id)}
              <button
                aria-pressed={current === id}
                aria-label={"Toon bron " + (ids.indexOf(id) + 1)}
                class="cite"
                onclick={() => select(id)}>{ids.indexOf(id) + 1}</button
              >
            {/each}
          </p>
        {/each}
        <a class="link" href={resolve("/tijdlijn")}
          >Vergelijk de regels <ArrowRight size={16} /></a
        >
        <details>
          <summary>Hoe kwam dit antwoord tot stand?</summary>
          <p>
            Deze vaste samenvatting is vooraf geschreven voor dit dossier. Er
            draaide geen taalmodel tijdens je bezoek. De cijfers verwijzen naar {ids.length}
            letterlijke passages. Controleer de context in de publicatie.
          </p>
        </details>
      </section>
      <div class="sticky" bind:this={source} tabindex="-1">
        <div class="refs">
          Bronnen {#each ids as id, i (id)}<button
              class="cite"
              aria-pressed={id === current}
              onclick={() => (active = id)}>{i + 1}</button
            >{/each}
        </div>
        <div aria-live="polite"><Source item={passage(current)} /></div>
      </div>
    </div>
    <div class="again">
      <h2>Verder zoeken</h2>
      <Search />
    </div>
  {:else if page.url.searchParams.has("live") && import.meta.env.VITE_LOCAL_CHAT === "true"}
    <Live />
  {:else}
    <h1>Zoeken in het dossier</h1>
    {#key q}<Search initial={q} />{/key}
    <div class="headrow filters">
      <span aria-live="polite"
        >{hits.length} {hits.length === 1 ? "passage" : "passages"}</span
      >
      <select aria-label="Zoekmethode" bind:value={mode}
        ><option value="uitgebreid">Met synoniemen</option><option
          value="letterlijk">Letterlijk</option
        ></select
      >
    </div>
    {#if !hits.length}
      <div class="panel">
        <h3>Onvoldoende informatie</h3>
        <p>
          Geen passende tekst gevonden. Dit dossier gaat alleen over de Wet
          vaste huurcontracten. Probeer ‘studenten’, ‘renovatie’ of ‘Texel’.
        </p>
        <a class="link" href={resolve("/bronnen")}
          >Bekijk alle bronnen <ArrowRight size={16} /></a
        >
      </div>
    {:else}
      {#if related}
        <a class="related" href={resolve(`/onderzoek?vraag=${related.id}`)}
          ><span
            ><small>Gerelateerd voorbeeldantwoord</small>{related.title}</span
          ><ArrowRight size={18} /></a
        >
      {/if}
      <details>
        <summary>Bekijk de zoekanalyse</summary>
        <p>
          BM25 rangschikt de passages in je browser. Minimaal 40% van de
          zoektermen moet voorkomen. De score zegt niets over juridische
          juistheid.
        </p>
        {#each hits as h, i (h.p.id)}<p>
            {i + 1}. {h.p.ref} · {h.score.toFixed(2)} punten · {h.matched.join(
              ", ",
            )}
          </p>{/each}
        <a class="link" href={resolve("/benchmark")}
          >Bekijk de testset <ArrowRight size={16} /></a
        >
      </details>
      <div class="results">
        {#each hits as h (h.p.id)}<Source item={h.p} />{/each}
      </div>
    {/if}
  {/if}
  <div class="again">
    <h2>Andere vragen</h2>
    <Questions exclude={guide?.id} />
  </div>
</div>
