<script lang="ts">
  import { resolve } from "$app/paths";
  import FileSearchIcon from "@lucide/svelte/icons/file-search";
  import MessageSquareIcon from "@lucide/svelte/icons/message-square";
  import SlidersHorizontalIcon from "@lucide/svelte/icons/sliders-horizontal";
  import type { ChatStore } from "$lib/features/chat/chat.svelte";
  import ConversationHistoryPanel from "$lib/features/chat/conversation-history-panel.svelte";
  import type { ConversationHistoryStore } from "$lib/features/chat/conversation-history.svelte";
  import SettingsPanel from "$lib/features/settings/settings-panel.svelte";

  let {
    showBrand = true,
    idPrefix = "",
    chat,
    history,
    onNavigate = () => undefined,
  }: {
    showBrand?: boolean;
    idPrefix?: string;
    chat: ChatStore;
    history: ConversationHistoryStore;
    onNavigate?: () => void;
  } = $props();

  const historyHeadingId = $derived(`${idPrefix}geschiedenis-kop`);
  const aboutId = $derived(`${idPrefix}over-antwoorden`);
  let aboutDialog = $state<HTMLDialogElement>();
</script>

{#snippet menu()}
  <nav aria-label={`${idPrefix ? "Menu (lade)" : "Menu"}`}>
    <a
      href={resolve("/")}
      aria-current="page"
      class="flex min-h-[35px] items-center gap-3 rounded-[14px] bg-foreground/7 px-3 py-2.5 text-sm font-[650] focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-ring"
    >
      <MessageSquareIcon class="size-4" aria-hidden="true" />
      Chat
    </a>
    <a
      href={resolve("/onderzoek")}
      class="mt-0.5 flex min-h-[35px] items-center gap-3 rounded-[14px] px-3 py-2.5 text-sm font-[650] transition-colors hover:bg-foreground/5 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-ring"
    >
      <FileSearchIcon class="size-4" aria-hidden="true" />
      Onderzoek
    </a>
  </nav>
{/snippet}

<div class="flex h-full min-h-0 flex-col gap-3">
  {#if showBrand}
    <a
      href={resolve("/")}
      class="flex h-8 items-center self-start rounded-lg px-1.5 text-[17px] font-extrabold tracking-[-0.02em] focus-visible:outline-2 focus-visible:outline-ring"
    >
      Wetvia
    </a>
  {/if}
  <section
    class="flex min-h-0 flex-1 flex-col"
    aria-labelledby={historyHeadingId}
  >
    <h2 id={historyHeadingId} class="sr-only">Geschiedenis</h2>
    <ConversationHistoryPanel {chat} {history} {idPrefix} {onNavigate} {menu} />
  </section>

  <div class="flex flex-col gap-2">
    <button
      type="button"
      class="flex min-h-8 items-center gap-3 rounded-[14px] py-[9px] pr-2.5 pl-3 text-left text-[13px] font-semibold transition-colors hover:bg-foreground/5 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-ring"
      aria-haspopup="dialog"
      onclick={() => aboutDialog?.showModal()}
    >
      <SlidersHorizontalIcon class="size-4" aria-hidden="true" />
      Hoe Wetvia antwoordt
    </button>
    <div class="h-px bg-hair" aria-hidden="true"></div>
    <SettingsPanel {idPrefix} onClearAll={() => chat.clearAllConversations()} />
  </div>
</div>

<dialog
  bind:this={aboutDialog}
  class="m-auto w-[min(90vw,32rem)] rounded-card bg-card p-0 text-foreground shadow-lift-strong ring-1 ring-hair ring-inset backdrop:bg-[rgb(20_20_24/0.32)] backdrop:backdrop-blur-[2px]"
  aria-labelledby={`${aboutId}-kop`}
>
  <div class="space-y-4 p-6">
    <h2 id={`${aboutId}-kop`} class="text-xl font-extrabold tracking-tight">
      Hoe Wetvia antwoordt
    </h2>
    <ul class="list-disc space-y-2 pl-5 text-sm leading-relaxed">
      <li>
        Wetvia zoekt in een selectie van landelijke wetten en besluiten uit het
        Basiswettenbestand. Gemeentelijke regels en rechtspraak zitten er niet
        in.
      </li>
      <li>
        Elk punt in een antwoord verwijst naar een gevonden artikel. Punten met
        getallen of artikelnummers die niet in die bron staan, worden
        weggelaten.
      </li>
      <li>
        Als de bronnen geen duidelijk antwoord geven, zegt Wetvia dat het het
        niet zeker weet.
      </li>
      <li>
        Gesprekken worden alleen in deze browser bewaard. Bij Cloud (EU) gaan
        alleen uw huidige vraag en de gevonden bronnen naar de cloudaanbieder.
      </li>
      <li>Wetvia geeft juridische informatie, geen advies.</li>
    </ul>
    <div class="flex justify-end">
      <button
        type="button"
        class="min-h-10 rounded-full bg-foreground px-4 text-sm font-bold text-background focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        onclick={() => aboutDialog?.close()}
      >
        Sluiten
      </button>
    </div>
  </div>
</dialog>
