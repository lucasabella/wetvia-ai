<script lang="ts">
  import Trash2Icon from "@lucide/svelte/icons/trash-2";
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

<section aria-labelledby={headingId}>
  <h2 id={headingId} class="sr-only">Instellingen</h2>
  <p class="sr-only">
    {settings.ready
      ? "Instellingen beschikbaar"
      : "Instellingen niet beschikbaar"}
  </p>
  <button
    type="button"
    class="group/clear flex min-h-10 w-full items-center gap-2.5 rounded-xl p-[7px] text-left text-[13.5px] font-[650] transition-colors hover:bg-destructive/8 hover:text-destructive focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-ring"
    aria-haspopup="dialog"
    onclick={openClearDialog}
  >
    <span
      class="grid size-[26px] place-items-center rounded-full bg-foreground/6 text-muted-foreground group-hover/clear:bg-destructive/12 group-hover/clear:text-destructive"
      aria-hidden="true"
    >
      <Trash2Icon class="size-3.5" />
    </span>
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
