<script lang="ts">
  type ResponseV1 = {
    status: "gevonden" | "onzeker";
    peildatum: string;
    selections: { number: number; quote: string }[];
    sources: {
      score: number;
      source: {
        tekst: string;
        metadata: { bron_url: string; regeling_titel: string; artikel: string };
      };
    }[];
    model: string;
    retrieval_ms: number;
    generation_ms: number | null;
    rejected: number;
    threshold: number;
  };
  let date = $state(
    new Date().toLocaleDateString("sv-SE", { timeZone: "Europe/Amsterdam" }),
  );
  let query = $state("");
  let pending = $state(false);
  let result = $state<ResponseV1>();
  let error = $state("");
  async function ask(e: SubmitEvent) {
    e.preventDefault();
    if (pending || !query.trim()) return;
    pending = true;
    result = undefined;
    error = "";
    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ vraag: query, peildatum: date }),
        signal: AbortSignal.timeout(65000),
      });
      if (!response.ok) throw new Error();
      result = await response.json();
    } catch {
      error =
        "Zoeken mislukt. Controleer of de API, de database en het model beschikbaar zijn.";
    } finally {
      pending = false;
    }
  }
</script>

<h1>Zoek met AI</h1>
<p>
  Een taalmodel selecteert citaten uit de lokale wettenbank. Controleer altijd
  de volledige context. De vraag gaat naar de ingestelde modelprovider.
</p>
<form onsubmit={ask} class="panel" oninput={() => (result = undefined)}>
  <label
    >Vraag<input
      bind:value={query}
      required
      maxlength="2000"
      disabled={pending}
    /></label
  >
  <label
    >Peildatum<input
      type="date"
      bind:value={date}
      required
      disabled={pending}
    /></label
  >
  <button class="primary" disabled={pending || !query.trim()}
    >{pending ? "Bezig met zoeken…" : "Stel vraag"}</button
  >
</form>
<p role="status">{error}</p>
{#if result}
  <h2>
    {result.status === "onzeker"
      ? "Onvoldoende informatie"
      : "Geselecteerde citaten"} · {result.peildatum}
  </h2>
  {#each result.selections as item, i (i)}
    {@const meta = result.sources[item.number - 1].source.metadata}
    <blockquote>{item.quote}</blockquote>
    {#if meta.bron_url.startsWith("https://")}
      <!-- eslint-disable-next-line svelte/no-navigation-without-resolve -- External publication URL -->
      <a class="link" href={meta.bron_url} rel="noreferrer" target="_blank"
        >{meta.regeling_titel} · artikel {meta.artikel} ↗</a
      >{/if}
  {/each}
  <details>
    <summary>Analyse van het antwoord</summary>
    <p>
      {result.model} · Zoeken {result.retrieval_ms} ms · Model {result.generation_ms ===
      null
        ? "overgeslagen"
        : result.generation_ms + " ms"} · {result.rejected} afgekeurd · Drempel {result.threshold}
    </p>
    {#each result.sources as hit, i (i)}<p>
        {i + 1}. {hit.source.metadata.regeling_titel} · score {hit.score.toFixed(
          4,
        )}
      </p>
      <blockquote>{hit.source.tekst}</blockquote>{/each}
  </details>
{/if}
