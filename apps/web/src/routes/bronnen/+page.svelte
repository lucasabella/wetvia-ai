<script lang="ts">
  import { docs, excerpts } from "$lib/dossier/research";
  import Source from "$lib/dossier/Source.svelte";
  import Search from "$lib/dossier/Search.svelte";
  let filter = $state("");
  let filtered = $derived(
    excerpts.filter((e) => !filter || e.doc.label === filter),
  );
</script>

<section class="sub">
  <span class="label">Dossier 36 195</span>
  <h1>Officiële bronnen</h1>
  <p>
    Een selectie uit vijf publicaties, van de wijzigingswet uit 2016 tot het
    besluit van juni 2024. Deze historische selectie wordt niet automatisch
    bijgewerkt.
  </p>
  <Search />
  <div class="headrow filters">
    <label for="filter">{filtered.length} passages</label>
    <select id="filter" bind:value={filter}
      ><option value="">Alle publicaties</option
      >{#each docs as doc (doc.label)}<option value={doc.label}
          >{doc.label}</option
        >{/each}</select
    >
  </div>
  <div class="results">
    {#each filtered as item (item.id)}<Source {item} />{/each}
  </div>
</section>
