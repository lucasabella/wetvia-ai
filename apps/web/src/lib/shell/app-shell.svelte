<script lang="ts">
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
    if (
      chat.selectSource(turnId, chunkId) &&
      window.matchMedia("(max-width: 767px)").matches
    ) {
      sourcesOpen = true;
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

<div
  class="flex h-dvh flex-col overflow-hidden bg-background p-2.5 text-foreground md:grid md:grid-cols-[15rem_minmax(0,1fr)_19rem] md:gap-2.5 md:p-2.5 xl:grid-cols-[16.5rem_minmax(0,1fr)_23rem] 2xl:gap-3.5 2xl:p-3.5"
>
  <a
    href="#inhoud"
    class="sr-only bg-foreground font-bold text-background focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-full focus:px-4 focus:py-3"
  >
    Ga naar de inhoud
  </a>

  <aside
    class="hidden min-h-0 flex-col rounded-card bg-card px-2.5 py-3 shadow-lift ring-1 ring-hair ring-inset md:flex"
    aria-label="Zijbalk"
  >
    <LeftColumn {chat} {history} />
  </aside>
  <main id="inhoud" class="flex min-h-0 min-w-0 flex-1 flex-col">
    <ChatPanel
      {chat}
      title={conversationTitle}
      onSourceSelect={selectSource}
      {historyOpen}
      {sourcesOpen}
      onOpenHistory={() => (historyOpen = true)}
      onOpenSources={() => (sourcesOpen = true)}
    />
  </main>
  <aside
    class="hidden min-h-0 flex-col rounded-card bg-card shadow-lift ring-1 ring-hair ring-inset md:flex"
    aria-labelledby="bronnen-kop"
  >
    <h2
      id="bronnen-kop"
      class="shrink-0 px-4 pt-4 pb-2.5 text-[15px] font-extrabold tracking-tight"
    >
      Bronnen
    </h2>
    <SourcesPanel {sources} labelledBy="bronnen-kop" idPrefix="desktop-" />
  </aside>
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
