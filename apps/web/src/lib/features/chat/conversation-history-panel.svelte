<script lang="ts">
  import { tick, type Snippet } from "svelte";
  import PencilIcon from "@lucide/svelte/icons/pencil";
  import PlusIcon from "@lucide/svelte/icons/plus";
  import SearchIcon from "@lucide/svelte/icons/search";
  import XIcon from "@lucide/svelte/icons/x";

  import { groupConversations } from "./conversation-history.svelte";
  import type { ConversationHistoryStore } from "./conversation-history.svelte";
  import type { ChatStore } from "./chat.svelte";

  let {
    chat,
    history,
    idPrefix = "",
    onNavigate = () => undefined,
    menu,
  }: {
    chat: ChatStore;
    history: ConversationHistoryStore;
    idPrefix?: string;
    onNavigate?: () => void;
    menu?: Snippet;
  } = $props();

  let editingId = $state<string | null>(null);
  let renameValue = $state("");
  let renameInput = $state<HTMLInputElement>();
  let newConversationButton = $state<HTMLButtonElement>();
  let query = $state("");
  let shortcutKey = $state("Ctrl");
  const matches = $derived.by(() => {
    const needle = query.trim().toLocaleLowerCase("nl");
    return needle
      ? history.conversations.filter((conversation) =>
          conversation.title.toLocaleLowerCase("nl").includes(needle),
        )
      : history.conversations;
  });
  const groups = $derived(groupConversations(matches));

  $effect(() => {
    if (/Mac|iPhone|iPad/.test(navigator.userAgent)) {
      shortcutKey = "⌘";
    }
  });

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
    class="flex min-h-[38px] items-center gap-3 rounded-2xl bg-accent-soft py-2.5 pr-2.5 pl-3 text-left text-sm font-bold text-accent-strong transition-[filter] hover:brightness-[0.97] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-50"
    aria-keyshortcuts="Meta+K Control+K"
    onclick={startNewConversation}
    disabled={!history.ready}
  >
    <PlusIcon class="size-4" aria-hidden="true" />
    Nieuw gesprek
    <span class="ml-auto hidden gap-1 md:flex" aria-hidden="true">
      <kbd
        class="grid h-5 min-w-5 place-items-center rounded-md bg-primary/14 px-1.5 font-sans text-[11px] font-[650]"
        >{shortcutKey}</kbd
      >
      <kbd
        class="grid h-5 min-w-5 place-items-center rounded-md bg-primary/14 px-1.5 font-sans text-[11px] font-[650]"
        >K</kbd
      >
    </span>
  </button>

  {@render menu?.()}

  <label
    class="flex min-h-[34px] items-center gap-2 rounded-[14px] bg-foreground/5 px-3 py-[9px] text-muted-foreground focus-within:shadow-[inset_0_0_0_1.5px_var(--ring)]"
  >
    <SearchIcon class="size-4 shrink-0" aria-hidden="true" />
    <span class="sr-only">Zoek gesprekken</span>
    <input
      type="search"
      bind:value={query}
      placeholder="Zoek gesprekken"
      class="min-w-0 flex-1 bg-transparent px-0.5 text-[13.5px] font-medium text-foreground outline-none placeholder:text-muted-foreground"
    />
  </label>

  {#if history.storageError}
    <p
      class="rounded-xl bg-destructive/12 px-3 py-2 text-xs font-semibold text-destructive"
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

  <nav
    class="-mx-1 min-h-0 flex-1 overflow-y-auto px-1"
    aria-label="Gespreksgeschiedenis"
  >
    {#if !history.ready}
      <p class="mx-3 my-1 text-sm text-muted-foreground" role="status">
        Gesprekken laden…
      </p>
    {:else if history.conversations.length === 0}
      <p class="mx-3 my-1 text-sm text-muted-foreground">
        Nog geen gesprekken.
      </p>
    {:else if matches.length === 0}
      <p class="mx-3 my-1 text-sm text-muted-foreground" role="status">
        Geen gesprekken gevonden.
      </p>
    {:else}
      {#each groups as group (group.label)}
        <section
          aria-labelledby={`${idFor("history")}-${group.label.replaceAll(" ", "-")}`}
        >
          <h3
            id={`${idFor("history")}-${group.label.replaceAll(" ", "-")}`}
            class="mx-3 mt-1 mb-1.5 text-[11px] font-bold tracking-[0.08em] text-muted-foreground uppercase"
          >
            {group.label}
          </h3>
          <ul class="mb-3 grid grid-cols-[minmax(0,1fr)] gap-0.5">
            {#each group.conversations as conversation (conversation.id)}
              {@const active = chat.activeConversationId === conversation.id}
              <li
                class={`group/item rounded-xl transition-colors ${active ? "bg-primary/10" : "hover:bg-foreground/4"}`}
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
                      class="min-h-8 w-full rounded-[10px] bg-card px-2.5 text-[13.5px] font-semibold shadow-[inset_0_0_0_1.5px_var(--ring)] outline-none"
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
                  <div class="flex items-center">
                    <button
                      type="button"
                      id={`${idFor(conversation.id)}-select`}
                      class="block min-h-8 min-w-0 flex-1 truncate rounded-xl px-3 py-[9px] text-left text-[13.5px] leading-[14px] font-semibold focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-ring"
                      title={conversation.title}
                      aria-current={active ? "page" : undefined}
                      onclick={() => void selectConversation(conversation.id)}
                    >
                      {conversation.title}
                    </button>
                    {#if active}
                      <button
                        type="button"
                        class="grid size-6 shrink-0 place-items-center rounded-full text-muted-foreground hover:bg-card hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
                        aria-label={`Hernoem ${conversation.title}`}
                        onclick={() =>
                          void beginRename(conversation.id, conversation.title)}
                      >
                        <PencilIcon class="size-3" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        class="mr-1.5 grid size-6 shrink-0 place-items-center rounded-full text-muted-foreground hover:bg-destructive/12 hover:text-destructive focus-visible:outline-2 focus-visible:outline-ring"
                        aria-label={`Verwijder ${conversation.title}`}
                        onclick={() => void deleteConversation(conversation.id)}
                      >
                        <XIcon class="size-3.5" aria-hidden="true" />
                      </button>
                    {/if}
                  </div>
                {/if}
              </li>
            {/each}
          </ul>
        </section>
      {/each}
    {/if}
  </nav>
</section>
