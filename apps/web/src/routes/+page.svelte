<script lang="ts">
  import { resolve } from "$app/paths";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  import History from "@lucide/svelte/icons/history";
  import Search from "$lib/dossier/Search.svelte";
  import Questions from "$lib/dossier/Questions.svelte";
  import { docs, excerpts } from "$lib/dossier/research";
  let all = $state(false);
</script>

<section class="hero">
  <img
    src="/gracht.webp"
    alt=""
    width="1774"
    height="887"
    fetchpriority="high"
  />
  <div class="intro">
    <span class="label"><i></i>Dossier 36 195</span>
    <h1>Wat zegt de wet<br />over <em>huren?</em></h1>
    <p>
      Verken de Wet vaste huurcontracten. Van het Kamerdebat tot de letter van
      de wet.
    </p>
  </div>
  <Search />
  <div class="stats">
    {docs.length} officiële bronnen <b>·</b>
    {excerpts.length} passages <b>·</b> 2016 – 2024
  </div>
  {#if import.meta.env.VITE_LOCAL_CHAT === "true"}<a
      href={resolve("/onderzoek?live")}
      class="link">Zoek met AI in de wettenbank →</a
    >{/if}
</section>
<section>
  <div class="headrow">
    <h2>Uitgelichte vragen</h2>
    <button class="link" aria-expanded={all} onclick={() => (all = !all)}
      >{all ? "Minder vragen" : "Alle vragen"} <ArrowRight size={16} /></button
    >
  </div>
  <Questions {all} />
</section>
<a href={resolve("/tijdlijn")} class="banner"
  ><History size={25} />
  <div>
    <h3>Wat veranderde er op 1 juli 2024?</h3>
    <span>Vergelijk de oude en nieuwe regels voor tijdelijke huur.</span>
  </div>
  <strong>Bekijk tijdlijn <ArrowRight size={17} /></strong></a
>
