<script lang="ts">
  import { tick } from "svelte";
  import PlusIcon from "@lucide/svelte/icons/plus";

  import { groupConversations } from "./conversation-history.svelte";
  import type { ConversationHistoryStore } from "./conversation-history.svelte";
  import type { ChatStore } from "./chat.svelte";

  let {
    chat,
    history,
    idPrefix = "",
    onNavigate = () => undefined,
  }: {
    chat: ChatStore;
    history: ConversationHistoryStore;
    idPrefix?: string;
    onNavigate?: () => void;
  } = $props();

  let editingId = $state<string | null>(null);
  let renameValue = $state("");
  let renameInput = $state<HTMLInputElement>();
  let newConversationButton = $state<HTMLButtonElement>();
  const groups = $derived(groupConversations(history.conversations));

  async function beginRename(id: string, title: string): Promise<void> {
    editingId = id;
    renameValue = title;
    await tick();
    renameInput?.focus();
    renameInput?.select();
  }

  async function saveRename(id: string): Promise<void> {
    if (await chat.renameConversation(id, renameValue)) {
      editingId = null;
      renameValue = "";
      await tick();
      document.getElementById(`${idFor(id)}-select`)?.focus();
    }
  }

  async function cancelRename(id: string): Promise<void> {
    editingId = null;
    renameValue = "";
    await tick();
    document.getElementById(`${idFor(id)}-select`)?.focus();
  }

  async function selectConversation(id: string): Promise<void> {
    await chat.openConversation(id);
    onNavigate();
  }

  async function deleteConversation(id: string): Promise<void> {
    await chat.deleteConversation(id);
    if (editingId === id) {
      editingId = null;
    }
    await tick();
    newConversationButton?.focus();
  }

  function startNewConversation(): void {
    chat.newConversation();
    onNavigate();
  }

  function idFor(value: string): string {
    return `${idPrefix}${value.replaceAll(/[^a-zA-Z0-9_-]/g, "-")}`;
  }
</script>

<section class="flex min-h-0 flex-1 flex-col gap-3" aria-label="Gesprekken">
  <button
    type="button"
    bind:this={newConversationButton}
    class="flex min-h-10 items-center gap-2.5 rounded-[14px] bg-accent px-3 text-left text-sm font-bold text-accent-strong transition-[transform,background-color] duration-300 ease-[cubic-bezier(0.34,1.56,0.64,1)] hover:-translate-y-0.5 hover:bg-primary/18 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring active:scale-[0.98] disabled:opacity-50"
    onclick={startNewConversation}
    disabled={!history.ready}
  >
    <PlusIcon class="size-4" aria-hidden="true" />
    Nieuw gesprek
  </button>

  {#if history.storageError}
    <p
      class="mx-1 rounded-xl bg-destructive/12 px-3 py-2 text-xs font-semibold text-destructive"
      role="status"
    >
      {history.storageError}
    </p>
  {/if}
  {#if history.skippedRecords > 0}
    <p class="mx-3 text-xs text-muted-foreground" role="status">
      Een of meer gesprekken konden niet worden geladen. Andere gesprekken zijn
      beschikbaar gebleven.
    </p>
  {/if}

  <nav class="min-h-0 flex-1 overflow-y-auto" aria-label="Gespreksgeschiedenis">
    {#if !history.ready}
      <p class="mx-3 my-1 text-sm text-muted-foreground" role="status">
        Gesprekken laden…
      </p>
    {:else if history.conversations.length === 0}
      <p class="mx-3 my-1 text-sm text-muted-foreground">
        Nog geen gesprekken.
      </p>
    {:else}
      {#each groups as group (group.label)}
        <section
          aria-labelledby={`${idFor("history")}-${group.label.replaceAll(" ", "-")}`}
        >
          <h3
            id={`${idFor("history")}-${group.label.replaceAll(" ", "-")}`}
            class="mx-3 mt-3 mb-1.5 text-[11px] font-bold tracking-[0.08em] text-muted-foreground uppercase"
          >
            {group.label}
          </h3>
          <ul class="grid grid-cols-[minmax(0,1fr)] gap-0.5">
            {#each group.conversations as conversation (conversation.id)}
              {@const active = chat.activeConversationId === conversation.id}
              <li
                class={`rounded-xl transition-colors ${active ? "bg-primary/10" : "hover:bg-foreground/5"}`}
              >
                {#if editingId === conversation.id}
                  <form
                    class="space-y-2 p-1"
                    onsubmit={(event) => {
                      event.preventDefault();
                      void saveRename(conversation.id);
                    }}
                  >
                    <label
                      class="sr-only"
                      for={`${idFor(conversation.id)}-rename`}
                    >
                      Gesprek hernoemen
                    </label>
                    <input
                      id={`${idFor(conversation.id)}-rename`}
                      bind:this={renameInput}
                      bind:value={renameValue}
                      maxlength="60"
                      class="min-h-9 w-full rounded-[10px] bg-card px-2.5 text-[13.5px] font-semibold shadow-[inset_0_0_0_1.5px_var(--ring)] outline-none"
                    />
                    <div class="flex gap-1.5 px-1 pb-1">
                      <button
                        type="submit"
                        class="min-h-7 rounded-full bg-primary px-3 text-xs font-bold text-primary-foreground"
                      >
                        Opslaan
                      </button>
                      <button
                        type="button"
                        class="min-h-7 rounded-full px-3 text-xs font-bold text-muted-foreground hover:bg-foreground/5 hover:text-foreground"
                        onclick={() => void cancelRename(conversation.id)}
                      >
                        Annuleren
                      </button>
                    </div>
                  </form>
                {:else}
                  <button
                    type="button"
                    id={`${idFor(conversation.id)}-select`}
                    class="block w-full truncate rounded-xl px-3 py-1.5 text-left text-[13px] font-semibold focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-ring"
                    aria-current={active ? "page" : undefined}
                    onclick={() => void selectConversation(conversation.id)}
                  >
                    {conversation.title}
                  </button>
                  {#if active}
                    <div class="flex gap-1 px-1.5 pb-1.5">
                      <button
                        type="button"
                        class="min-h-6 rounded-full px-2 text-xs font-bold text-muted-foreground hover:bg-card hover:text-foreground"
                        aria-label={`Hernoem ${conversation.title}`}
                        onclick={() =>
                          void beginRename(conversation.id, conversation.title)}
                      >
                        Hernoem
                      </button>
                      <button
                        type="button"
                        class="min-h-6 rounded-full px-2 text-xs font-bold text-muted-foreground hover:bg-destructive/12 hover:text-destructive"
                        aria-label={`Verwijder ${conversation.title}`}
                        onclick={() => void deleteConversation(conversation.id)}
                      >
                        Verwijder
                      </button>
                    </div>
                  {/if}
                {/if}
              </li>
            {/each}
          </ul>
        </section>
      {/each}
    {/if}
  </nav>
</section>
