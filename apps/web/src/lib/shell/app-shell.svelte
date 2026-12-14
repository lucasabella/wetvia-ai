<script lang="ts">
  import XIcon from "@lucide/svelte/icons/x";
  import { env } from "$env/dynamic/public";
  import { createWetviaClient, streamChatEvents } from "@wetvia/api-client";
  import ChatPanel from "$lib/features/chat/chat-panel.svelte";
  import { ChatStore } from "$lib/features/chat/chat.svelte";
  import { ConversationHistoryStore } from "$lib/features/chat/conversation-history.svelte";
  import { DexieConversationRepository } from "$lib/features/chat/dexie-conversation-repository";
  import { SourcesStore } from "$lib/features/sources/sources.svelte";
  import SourcesPanel from "$lib/features/sources/sources-panel.svelte";
  import LeftColumn from "$lib/shell/left-column.svelte";
  import { DESKTOP_MEDIA_QUERY, sheetStaysOpen } from "$lib/shell/sheets";
  import * as Sheet from "$lib/ui/sheet/index.js";

  let historyOpen = $state(false);
  let sourcesOpen = $state(false);
  let sidebarOpen = $state(true);
  // The sources column stays closed until a reader opens a source.
  let sourcesPanelOpen = $state(false);
  const columns = $derived(
    sidebarOpen && sourcesPanelOpen
      ? "md:grid-cols-[15rem_minmax(0,1fr)_20rem] lg:grid-cols-[16.3125rem_minmax(0,1fr)_20rem] xl:grid-cols-[16.3125rem_minmax(0,1fr)_24rem]"
      : sidebarOpen
        ? "md:grid-cols-[15rem_minmax(0,1fr)] lg:grid-cols-[16.3125rem_minmax(0,1fr)]"
        : sourcesPanelOpen
          ? "md:grid-cols-[minmax(0,1fr)_20rem] xl:grid-cols-[minmax(0,1fr)_24rem]"
          : "md:grid-cols-[minmax(0,1fr)]",
  );
  const sources = new SourcesStore();
  const apiClient = createWetviaClient({
    baseUrl: env.PUBLIC_API_BASE_URL?.trim() || "",
  });
  const history = new ConversationHistoryStore(
    new DexieConversationRepository(),
  );
  const chat = new ChatStore(
    (request, options) => streamChatEvents(apiClient, request, options),
    sources,
    history,
  );

  $effect(() => {
    void chat.hydrate();
  });

  $effect(() => {
    let current = true;
    void apiClient
      .GET("/api/health")
      .then(({ data, error }) => {
        if (current) {
          if (data && !error) {
            chat.setConfiguredChatModes(
              data.configured_chat_modes,
              data.cloud_processor ?? null,
            );
          } else {
            chat.setModeAvailabilityError();
          }
        }
      })
      .catch(() => {
        if (current) {
          chat.setModeAvailabilityError();
        }
      });
    return () => {
      current = false;
    };
  });

  const conversationTitle = $derived(
    history.conversations.find(
      (conversation) => conversation.id === chat.activeConversationId,
    )?.title ?? "Nieuw gesprek",
  );

  function selectSource(turnId: string, chunkId: string): void {
    if (!chat.selectSource(turnId, chunkId)) {
      return;
    }
    if (window.matchMedia("(max-width: 767px)").matches) {
      sourcesOpen = true;
    } else {
      sourcesPanelOpen = true;
    }
  }

  $effect(() => {
    void chat.activeConversationId;
    sourcesPanelOpen = false;
  });

  function startWithShortcut(event: KeyboardEvent): void {
    if (
      (event.metaKey || event.ctrlKey) &&
      !event.altKey &&
      !event.shiftKey &&
      event.key.toLowerCase() === "k" &&
      history.ready
    ) {
      event.preventDefault();
      chat.newConversation();
      historyOpen = false;
      document.getElementById("vraag-invoer")?.focus();
    }
  }

  $effect(() => {
    const media = window.matchMedia(DESKTOP_MEDIA_QUERY);
    const closeOnDesktop = () => {
      historyOpen = sheetStaysOpen(historyOpen, media.matches);
      sourcesOpen = sheetStaysOpen(sourcesOpen, media.matches);
    };
    closeOnDesktop();
    media.addEventListener("change", closeOnDesktop);
    return () => media.removeEventListener("change", closeOnDesktop);
  });
</script>

<svelte:window onkeydown={startWithShortcut} />

<div
  class={`relative flex h-dvh flex-col gap-2.5 overflow-hidden bg-background p-2.5 text-foreground md:grid md:gap-3 md:p-3.5 ${columns}`}
>
  <a
    href="#inhoud"
    class="sr-only bg-foreground font-bold text-background focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-full focus:px-4 focus:py-3"
  >
    Ga naar de inhoud
  </a>

  {#if sidebarOpen}
    <aside
      id="zijbalk"
      class="relative hidden min-h-0 flex-col rounded-card bg-card px-3 py-4 shadow-card md:flex"
      aria-label="Zijbalk"
    >
      <LeftColumn {chat} {history} />
    </aside>
  {/if}
  <main id="inhoud" class="relative flex min-h-0 min-w-0 flex-1 flex-col">
    <ChatPanel
      {chat}
      title={conversationTitle}
      onSourceSelect={selectSource}
      {historyOpen}
      {sidebarOpen}
      onOpenHistory={() => (historyOpen = true)}
      onToggleSidebar={() => (sidebarOpen = !sidebarOpen)}
    />
  </main>
  {#if sourcesPanelOpen}
    <aside
      class="relative hidden min-h-0 flex-col overflow-hidden rounded-card bg-card shadow-card md:flex"
      aria-labelledby="bronnen-kop"
    >
      <div class="flex h-14 shrink-0 items-center gap-2 pr-2.5 pl-[18px]">
        <h2 id="bronnen-kop" class="flex-1 text-sm font-[750]">Bronnen</h2>
        <button
          type="button"
          class="grid size-[33px] place-items-center rounded-full text-muted-foreground hover:bg-foreground/6 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          onclick={() => (sourcesPanelOpen = false)}
        >
          <XIcon class="size-[18px]" aria-hidden="true" />
          <span class="sr-only">Bronnen sluiten</span>
        </button>
      </div>
      <SourcesPanel {sources} labelledBy="bronnen-kop" idPrefix="desktop-" />
    </aside>
  {/if}
</div>

<Sheet.Root bind:open={historyOpen}>
  <Sheet.Content
    id="geschiedenis-sheet"
    side="left"
    class="w-[min(100%,20rem)] bg-card px-3 pb-4 md:hidden"
  >
    <Sheet.Header>
      <Sheet.Title>Geschiedenis</Sheet.Title>
    </Sheet.Header>
    <LeftColumn
      showBrand={false}
      idPrefix="drawer-"
      {chat}
      {history}
      onNavigate={() => (historyOpen = false)}
    />
  </Sheet.Content>
</Sheet.Root>

<Sheet.Root bind:open={sourcesOpen}>
  <Sheet.Content
    id="bronnen-sheet"
    side="bottom"
    class="max-h-[80vh] rounded-t-card bg-card md:hidden"
  >
    <Sheet.Header>
      <Sheet.Title id="bronnen-sheet-kop">Bronnen</Sheet.Title>
    </Sheet.Header>
    <SourcesPanel {sources} labelledBy="bronnen-sheet-kop" idPrefix="mobile-" />
  </Sheet.Content>
</Sheet.Root>
