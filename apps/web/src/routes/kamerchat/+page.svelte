<script lang="ts">
  import { resolve } from "$app/paths";
  import Kamerchat from "$kamer/Kamerchat.svelte";
  import { demo } from "$kamer/api/client";
  import Disclaimer from "$kamer/components/Disclaimer.svelte";
</script>

<div class="kamer flex min-h-dvh flex-col lg:h-dvh lg:overflow-hidden">
  <header class="shrink-0 border-b border-line bg-surface px-4 py-3">
    <div class="flex items-center justify-between gap-6">
      <h1 class="text-xl font-semibold">Kamerchat</h1>
      <a href={resolve("/")} class="text-sm underline underline-offset-4"
        >← Wetvia</a
      >
    </div>
    {#if demo}
      <p class="mt-1 text-sm text-muted">
        Demo · Zoek in fragmenten uit de Tweede Kamer van 19 december 2023 en 30
        januari 2024. Je ziet letterlijke citaten, zonder taalmodel.
      </p>
    {/if}
  </header>
  <main
    id="inhoud"
    class="mx-auto w-full max-w-[104rem] flex-1 p-3 lg:min-h-0 lg:overflow-hidden"
  >
    <Kamerchat />
  </main>
  <footer class="border-t border-line bg-surface px-4 py-2 text-xs text-muted">
    {#if demo}Gesprekken en beoordelingen blijven in deze browser. Bron: Tweede
      Kamer Open Data.{:else}<Disclaimer />{/if}
  </footer>
</div>
