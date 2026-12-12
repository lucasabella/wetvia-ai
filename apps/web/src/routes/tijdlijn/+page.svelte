<script lang="ts">
  import { passage } from "$lib/dossier/research";
  import Source from "$lib/dossier/Source.svelte";
  const aspects = [
    {
      name: "Duur",
      old: "De regeling uit 2016 maakte onderscheid tussen zelfstandige woonruimte (twee jaar) en onzelfstandige woonruimte (vijf jaar).",
      new: "Bij nieuwe contracten geldt als hoofdregel dat de huur niet vanzelf eindigt. De uitzondering voor aangewezen groepen geldt voor maximaal twee jaar.",
      a: "term",
      b: "exception",
    },
    {
      name: "Einddatum",
      old: "Bij de korte contracten moest de verhuurder het einde schriftelijk aankondigen.",
      new: "Voor de uitzonderingsgroepen blijft de termijn hetzelfde. Meld de einddatum tussen drie maanden en één maand voor afloop.",
      a: "term",
      b: "notice",
    },
    {
      name: "Overgangsrecht",
      old: "Voor eerder gesloten contracten blijven de oude artikelen 249 en 271 van toepassing.",
      new: "De Wet vaste huurcontracten ging in op 1 juli 2024. De datum van sluiten bepaalt welke versie van die artikelen geldt.",
      a: "transition",
      b: "start",
    },
  ];
  let index = $state(0);
  let topic = $derived(aspects[index]);
  const events = ["term", "why", "speaker", "standard", "start"];
  let selected = $state("speaker");
</script>

<section class="sub">
  <span class="label">Tijdlijn · 2016 – 2024</span>
  <h1>Van tijdelijk naar vast</h1>
  <p>
    Wat veranderde er voor nieuwe huurcontracten op 1 juli 2024? Vergelijk de
    twee wijzigingswetten per onderwerp.
  </p>
  <div class="switch">
    {#each aspects as a, i (a.name)}<button
        aria-pressed={index === i}
        onclick={() => (index = i)}>{a.name}</button
      >{/each}
  </div>
  <div class="results" aria-live="polite">
    {#each [topic.a, topic.b] as id, i (i)}
      <div class="column">
        <span class="label">{i ? "Vanaf 1 juli 2024" : "Vóór 1 juli 2024"}</span
        >
        <p class="claim">{i ? topic.new : topic.old}</p>
        <div class="laws">
          {#if i && index === 0}<Source item={passage("standard")} />{/if}
          <Source item={passage(id)} />
        </div>
      </div>
    {/each}
  </div>
  <div class="again"><h2>Van voorstel naar wet</h2></div>
  <div class="split">
    <div class="timeline">
      {#each events as id (id)}
        {@const doc = passage(id).doc}
        <button aria-pressed={selected === id} onclick={() => (selected = id)}
          ><small>{doc.date}</small>{doc.title}</button
        >
      {/each}
    </div>
    <div aria-live="polite"><Source item={passage(selected)} /></div>
  </div>
</section>
