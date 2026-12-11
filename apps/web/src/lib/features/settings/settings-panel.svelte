<script lang="ts">
  import { SettingsStore } from "./settings.svelte";

  let {
    idPrefix = "",
    onClearAll,
  }: { idPrefix?: string; onClearAll: () => Promise<void> } = $props();

  const settings = new SettingsStore();
  const headingId = $derived(`${idPrefix}instellingen-kop`);
  let clearDialog = $state<HTMLDialogElement>();

  function openClearDialog(): void {
    clearDialog?.showModal();
  }

  async function confirmClearAll(): Promise<void> {
    await onClearAll();
    clearDialog?.close();
  }
</script>

<section aria-labelledby={headingId} class="mt-auto px-1">
  <h2 id={headingId} class="sr-only">Instellingen</h2>
  <p class="sr-only">
    {settings.ready
      ? "Instellingen beschikbaar"
      : "Instellingen niet beschikbaar"}
  </p>
  <button
    type="button"
    class="min-h-8 rounded-full px-2 text-left text-xs font-bold text-muted-foreground hover:bg-destructive/12 hover:text-destructive focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
    onclick={openClearDialog}
  >
    Wis alle gesprekken
  </button>

  <dialog
    bind:this={clearDialog}
    class="m-auto w-[min(90vw,28rem)] rounded-card bg-card p-0 text-foreground shadow-lift-strong ring-1 ring-hair ring-inset backdrop:bg-[rgb(20_20_24/0.32)] backdrop:backdrop-blur-[2px]"
    aria-labelledby={`${headingId}-wis-kop`}
    aria-describedby={`${headingId}-wis-uitleg`}
  >
    <div class="space-y-4 p-6">
      <h3
        id={`${headingId}-wis-kop`}
        class="text-xl font-extrabold tracking-tight"
      >
        Alle gesprekken wissen?
      </h3>
      <p id={`${headingId}-wis-uitleg`} class="text-sm leading-relaxed">
        Dit verwijdert alle gesprekken uit deze browser. Dit kan niet ongedaan
        worden gemaakt.
      </p>
      <div class="flex justify-end gap-2">
        <button
          type="button"
          class="min-h-10 rounded-full px-4 text-sm font-bold hover:bg-foreground/6 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          onclick={() => clearDialog?.close()}
        >
          Annuleren
        </button>
        <button
          type="button"
          class="min-h-10 rounded-full bg-destructive px-4 text-sm font-bold text-destructive-foreground hover:bg-destructive/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          onclick={() => void confirmClearAll()}
        >
          Wis alles
        </button>
      </div>
    </div>
  </dialog>
</section>
