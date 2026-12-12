<script lang="ts">
  import { passage, cases } from "$lib/dossier/research";
  import { measure, type Experiment } from "$lib/dossier/experiment";
  import Source from "$lib/dossier/Source.svelte";
  const configs = [
    ["letterlijk", "BM25"],
    ["uitgebreid", "BM25 + synoniemen"],
    ["vector", "MiniLM"],
    ["hybride", "Hybride"],
  ] as const;
  let mode = $state<Experiment>("hybride");
  let threshold = $state(0.4);
  const reports = $derived(
    configs.map(([id, label]) => ({ id, label, ...measure(id, threshold) })),
  );
  const report = $derived(reports.find((r) => r.id === mode)!);
  const percent = (n: number) => Math.round(n * 100) + "%";
  let expanded = $state("");
</script>

<section class="sub">
  <span class="label">Zoekkwaliteit · Experiment</span>
  <h1>Hoe goed zoekt Wetvia?</h1>
  <p>
    Vergelijk vier zoekmethoden op {cases.length} vaste vragen. Verhoog de drempel
    voor de vectorzoeker en ontdek welke relevante passages ook verdwijnen.
  </p>
  <div class="lab panel">
    <div>
      {#each reports as r (r.id)}
        <button
          class="meter"
          aria-pressed={mode === r.id}
          onclick={() => (mode = r.id)}
          ><span>{r.label}</span><span class="barbg"
            ><span style:width={percent(r.recall)}></span></span
          ><strong>{percent(r.recall)}</strong></button
        >
      {/each}
    </div>
    <div>
      <label for="threshold"
        >Minimale cosinusgelijkenis · {threshold.toFixed(2)}</label
      >
      <input
        id="threshold"
        type="range"
        min="0"
        max="1"
        step="0.05"
        bind:value={threshold}
      />
      <p>
        De drempel beïnvloedt MiniLM en hybride zoeken. De balken tonen
        Recall@3.
      </p>
      <button class="link" onclick={() => (threshold = 0.4)}
        >Herstel drempel</button
      >
    </div>
  </div>
  <h2>{report.label}</h2>
  <div class="cards" aria-live="polite">
    <div class="panel">
      <span class="label">Recall @ 3</span>
      <h2>{percent(report.recall)}</h2>
      Juiste passage in de top drie
    </div>
    <div class="panel">
      <span class="label">MRR</span>
      <h2>{report.mrr.toFixed(2)}</h2>
      Gemiddelde omgekeerde rang
    </div>
    <div class="panel">
      <span class="label">Geen resultaat</span>
      <h2>{report.abstained} / {report.total}</h2>
      Terecht geen passage getoond
    </div>
  </div>
  <details>
    <summary>Wat meten we precies?</summary>
    <p>
      BM25 zoekt in tekst en opschrift. Minimaal 40% van de unieke zoektermen na
      filtering moet voorkomen. Met woordvarianten wordt bijvoorbeeld
      ‘studenten’ gekoppeld aan ‘studie’.
    </p>
    <p>
      De cosinusscores van meertalige MiniLM-embeddings zijn vooraf berekend. Je
      browser past de drempel toe en voegt voor hybride zoeken de twee
      ranglijsten samen met Reciprocal Rank Fusion (k = 60), op basis van BM25
      met synoniemen en MiniLM.
    </p>
    <p>
      Voor 14 vragen is één doelpassage gekozen. Bij een misser krijgt de
      rangscore nul. Vier vragen buiten het dossier testen of het systeem geen
      resultaat geeft.
    </p>
    <p>
      <strong>Beperking.</strong> Deze ontwikkelset is gebruikt bij het maken van
      de zoekfunctie. De uitkomsten voorspellen geen prestaties op nieuwe vragen.
      Dit is geen juridische beoordeling of meting van het taalmodel of de hybride
      wettenbank.
    </p>
  </details>
  <div class="again"><h2>Controleer elke zoekvraag</h2></div>
  {#each report.rows as row (row.q)}
    <button
      class="row"
      aria-expanded={expanded === row.q}
      onclick={() => (expanded = expanded === row.q ? "" : row.q)}
    >
      <span
        >{row.q}<small
          >Doel: {row.expected
            ? passage(row.expected).ref
            : "Geen passage"}</small
        ></span
      >
      <span class:miss={!row.ok}
        >{row.position
          ? "Rang " + row.position
          : row.ok
            ? "Geen resultaat"
            : row.expected
              ? "Gemist"
              : "Onterecht resultaat"}
        {expanded === row.q ? "−" : "+"}</span
      >
    </button>
    {#if expanded === row.q}
      <div class="results">
        {#each row.hits.slice(0, 3) as hit, i (hit.p.id)}
          <div>
            <p>
              #{i + 1} · Score {hit.score.toFixed(4)}
              {hit.p.id === row.expected ? "· Doelpassage" : ""}
            </p>
            <Source item={hit.p} />
          </div>
        {:else}<p>Geen passage boven de drempel.</p>{/each}
        {#if row.expected && (!row.position || row.position > 3)}<div>
            <p>Gemiste doelpassage</p>
            <Source item={passage(row.expected)} />
          </div>{/if}
      </div>
    {/if}
  {/each}
</section>
