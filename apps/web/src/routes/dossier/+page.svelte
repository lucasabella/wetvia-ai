<script lang="ts">
  import { resolve } from "$app/paths";
  import Search from "$lib/dossier/Search.svelte";
  import Questions from "$lib/dossier/Questions.svelte";
</script>

<div class="home">
  <h1>Wet vaste huurcontracten</h1>
  <p>
    Wat veranderde er op 1 juli 2024? <a
      class="link"
      href={resolve("/tijdlijn")}>Vergelijk de regels</a
    >
  </p>
  <Search />
  {#if import.meta.env.VITE_LOCAL_CHAT === "true"}<a
      class="link"
      href={resolve("/onderzoek?live")}>Zoek met AI in de wettenbank</a
    >{/if}
  <h2>Veelgestelde vragen</h2>
  <Questions />
</div>
