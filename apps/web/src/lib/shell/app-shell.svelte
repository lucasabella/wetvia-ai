<script lang="ts">
  import { resolve } from "$app/paths";
  import { env } from "$env/dynamic/public";
  import { createWetviaClient, streamChatEvents } from "@wetvia/api-client";
  import LibraryIcon from "@lucide/svelte/icons/library";
  import MenuIcon from "@lucide/svelte/icons/menu";
  import ChatPanel from "$lib/features/chat/chat-panel.svelte";
  import { ChatStore } from "$lib/features/chat/chat.svelte";
  import { ConversationHistoryStore } from "$lib/features/chat/conversation-history.svelte";
  import { DexieConversationRepository } from "$lib/features/chat/dexie-conversation-repository";
  import { SourcesStore } from "$lib/features/sources/sources.svelte";
  import SourcesPanel from "$lib/features/sources/sources-panel.svelte";
  import LeftColumn from "$lib/shell/left-column.svelte";
  import WetviaLogo from "$lib/shell/wetvia-logo.svelte";
  import { DESKTOP_MEDIA_QUERY, sheetStaysOpen } from "$lib/shell/sheets";
  import { Button } from "$lib/ui/button/index.js";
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

<div class="flex h-dvh flex-col overflow-hidden bg-background text-foreground">
  <a
    href="#inhoud"
    class="sr-only bg-background text-foreground focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:px-3 focus:py-2 focus:ring-2 focus:ring-ring"
  >
    Ga naar de inhoud
  </a>

  <header
    class="flex items-center gap-2 border-b border-lijn px-3 py-2 md:hidden"
  >
    <Button
      variant="ghost"
      size="icon"
      aria-expanded={historyOpen}
      aria-controls="geschiedenis-sheet"
      onclick={() => (historyOpen = true)}
    >
      <MenuIcon />
      <span class="sr-only">Geschiedenis</span>
    </Button>
    <a
      href={resolve("/")}
      class="flex items-center gap-2 text-lg font-bold tracking-tight text-primary"
    >
      <WetviaLogo size={28} />
      <span class="text-foreground">Wetvia</span>
    </a>
    <Button
      variant="outline"
      class="ml-auto border-lijn"
      aria-expanded={sourcesOpen}
      aria-controls="bronnen-sheet"
      onclick={() => (sourcesOpen = true)}
    >
      <LibraryIcon />
      Bronnen
    </Button>
  </header>

  <div
    class="grid min-h-0 flex-1 md:grid-cols-[15rem_minmax(0,1fr)_20rem] lg:grid-cols-[16rem_minmax(0,1fr)_26rem]"
  >
    <aside
      class="hidden min-h-0 flex-col border-r border-lijn px-4 pb-4 md:flex"
      aria-label="Zijbalk"
    >
      <LeftColumn {chat} {history} />
    </aside>
    <main id="inhoud" class="min-h-0 min-w-0">
      <ChatPanel {chat} onSourceSelect={selectSource} />
    </main>
    <aside
      class="hidden min-h-0 flex-col border-l border-lijn bg-kantlijn md:flex"
      aria-labelledby="bronnen-kop"
    >
      <h2
        id="bronnen-kop"
        class="flex h-16 shrink-0 items-center border-b border-lijn px-5 text-sm font-bold"
      >
        Bronnen
      </h2>
      <SourcesPanel {sources} labelledBy="bronnen-kop" idPrefix="desktop-" />
    </aside>
  </div>
</div>

<Sheet.Root bind:open={historyOpen}>
  <Sheet.Content
    id="geschiedenis-sheet"
    side="left"
    class="w-[min(100%,20rem)] px-4 pb-4 md:hidden"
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
    class="max-h-[75vh] bg-kantlijn md:hidden"
  >
    <Sheet.Header>
      <Sheet.Title id="bronnen-sheet-kop">Bronnen</Sheet.Title>
    </Sheet.Header>
    <SourcesPanel {sources} labelledBy="bronnen-sheet-kop" idPrefix="mobile-" />
  </Sheet.Content>
</Sheet.Root>
