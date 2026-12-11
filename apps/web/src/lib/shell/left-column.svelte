<script lang="ts">
  import { resolve } from "$app/paths";
  import type { ChatStore } from "$lib/features/chat/chat.svelte";
  import ConversationHistoryPanel from "$lib/features/chat/conversation-history-panel.svelte";
  import type { ConversationHistoryStore } from "$lib/features/chat/conversation-history.svelte";
  import SettingsPanel from "$lib/features/settings/settings-panel.svelte";
  import WetviaLogo from "$lib/shell/wetvia-logo.svelte";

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
</script>

<div class="flex h-full min-h-0 flex-col gap-6">
  {#if showBrand}
    <div
      class="-mx-4 flex h-16 shrink-0 items-center border-b border-lijn px-4"
    >
      <a
        href={resolve("/")}
        class="flex items-center gap-2.5 rounded-md text-xl font-bold tracking-tight text-primary"
      >
        <WetviaLogo size={32} />
        <span class="text-foreground">Wetvia</span>
      </a>
    </div>
  {/if}
  <section
    class="flex min-h-0 flex-1 flex-col gap-5"
    aria-labelledby={historyHeadingId}
  >
    <h2 id={historyHeadingId} class="sr-only">Geschiedenis</h2>
    <ConversationHistoryPanel {chat} {history} {idPrefix} {onNavigate} />
    <SettingsPanel {idPrefix} onClearAll={() => chat.clearAllConversations()} />
  </section>
</div>
