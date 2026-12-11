<script lang="ts">
  import { resolve } from "$app/paths";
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
</script>

<div class="flex h-full min-h-0 flex-col gap-2">
  {#if showBrand}
    <a
      href={resolve("/")}
      class="flex h-9 items-center self-start rounded-lg px-2 text-[17px] font-extrabold tracking-[-0.02em] focus-visible:outline-2 focus-visible:outline-ring"
    >
      Wetvia
    </a>
  {/if}
  <section
    class="flex min-h-0 flex-1 flex-col gap-3"
    aria-labelledby={historyHeadingId}
  >
    <h2 id={historyHeadingId} class="sr-only">Geschiedenis</h2>
    <ConversationHistoryPanel {chat} {history} {idPrefix} {onNavigate} />
    <SettingsPanel {idPrefix} onClearAll={() => chat.clearAllConversations()} />
  </section>
</div>
