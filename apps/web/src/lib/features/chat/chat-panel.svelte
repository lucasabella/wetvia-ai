<script lang="ts">
  import ArrowUpIcon from "@lucide/svelte/icons/arrow-up";
  import CloudIcon from "@lucide/svelte/icons/cloud";
  import LibraryIcon from "@lucide/svelte/icons/library";
  import LockIcon from "@lucide/svelte/icons/lock";
  import MenuIcon from "@lucide/svelte/icons/menu";
  import WetviaLogo from "$lib/shell/wetvia-logo.svelte";
  import DropTitle from "$lib/ui/drop-title.svelte";
  import {
    STARTER_QUESTIONS,
    formatLongDate,
    type ChatStore,
  } from "./chat.svelte";
  import AnswerCard from "./answer-card.svelte";

  let {
    chat,
    title = "Nieuw gesprek",
    onSourceSelect,
    historyOpen = false,
    sourcesOpen = false,
    onOpenHistory,
    onOpenSources,
  }: {
    chat: ChatStore;
    title?: string;
    onSourceSelect: (turnId: string, chunkId: string) => void;
    historyOpen?: boolean;
    sourcesOpen?: boolean;
    onOpenHistory?: () => void;
    onOpenSources?: () => void;
  } = $props();

  const modeButton =
    "inline-flex min-h-8 items-center gap-1.5 rounded-full px-3 text-[13px] font-bold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:cursor-not-allowed";

  let textarea = $state<HTMLTextAreaElement>();
  let transcript = $state<HTMLDivElement>();
  let consentDialog = $state<HTMLDialogElement>();
  let cloudConsentOpen = $state(false);
  let submitAfterConsent = $state(false);
  let consentConversationId = $state<string | null>(null);
  let consentConversationGeneration = $state<number | null>(null);

  $effect(() => {
    const currentConversationId = chat.activeConversationId;
    const currentGeneration = chat.conversationGeneration;
    if (
      cloudConsentOpen &&
      (currentConversationId !== consentConversationId ||
        currentGeneration !== consentConversationGeneration)
    ) {
      cancelCloudChoice();
    }
    if (cloudConsentOpen && consentDialog && !consentDialog.open) {
      consentDialog.showModal();
    } else if (!cloudConsentOpen && consentDialog?.open) {
      consentDialog.close();
    }
  });

  function submit(event: SubmitEvent): void {
    event.preventDefault();
    void submitQuestion();
  }

  function handleKeydown(event: KeyboardEvent): void {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.isComposing &&
      !chat.sending
    ) {
      event.preventDefault();
      void submitQuestion();
    }
  }

  async function submitQuestion(): Promise<void> {
    if (chat.activeMode === "cloud" && chat.cloudAvailable !== true) {
      await chat.submit();
      return;
    }
    if (chat.activeMode === "cloud" && chat.requiresCloudConsent) {
      if (chat.requestCloudConsent()) {
        openCloudConsent(true);
      }
      return;
    }
    await chat.submit();
  }

  async function chooseMode(mode: "local" | "cloud"): Promise<void> {
    const result = await chat.selectMode(mode);
    if (result === "consent-required") {
      openCloudConsent(false);
    }
  }

  async function confirmCloudChoice(): Promise<void> {
    if (!isConsentConversationCurrent()) {
      cancelCloudChoice();
      return;
    }
    const shouldSubmit = submitAfterConsent;
    const confirmed = await chat.confirmCloudConsent();
    if (!confirmed) {
      return;
    }
    if (!isConsentConversationCurrent()) {
      cancelCloudChoice();
      return;
    }
    cloudConsentOpen = false;
    chat.cancelCloudConsent();
    clearConsentTarget();
    if (shouldSubmit) {
      await chat.submit();
    }
  }

  function cancelCloudChoice(event?: Event): void {
    event?.preventDefault();
    cloudConsentOpen = false;
    submitAfterConsent = false;
    chat.cancelCloudConsent();
    clearConsentTarget();
  }

  function openCloudConsent(shouldSubmit: boolean): void {
    submitAfterConsent = shouldSubmit;
    consentConversationId = chat.activeConversationId;
    consentConversationGeneration = chat.conversationGeneration;
    cloudConsentOpen = true;
  }

  function isConsentConversationCurrent(): boolean {
    return (
      chat.activeConversationId === consentConversationId &&
      chat.conversationGeneration === consentConversationGeneration
    );
  }

  function clearConsentTarget(): void {
    consentConversationId = null;
    consentConversationGeneration = null;
  }

  function useStarter(question: string): void {
    chat.draft = question;
    textarea?.focus();
  }

  $effect(() => {
    void chat.turns.length;
    const latest = chat.turns.at(-1);
    void latest?.answer;
    void latest?.status;
    if (transcript) {
      const reducedMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)",
      ).matches;
      // Bring the newest question to the top, so a long answer is read from its start.
      const latestTurn = transcript.lastElementChild;
      transcript.scrollTo({
        top:
          latestTurn instanceof HTMLElement
            ? latestTurn.offsetTop
            : transcript.scrollHeight,
        behavior: reducedMotion ? "auto" : "smooth",
      });
    }
  });
</script>

<section class="flex h-full min-h-0 flex-col" aria-labelledby="gesprek-kop">
  <header
    class="flex min-h-[50px] shrink-0 items-center gap-2 rounded-full bg-card p-1.5 shadow-lift ring-1 ring-hair ring-inset"
  >
    {#if onOpenHistory}
      <button
        type="button"
        class="grid size-[38px] shrink-0 place-items-center rounded-full hover:bg-foreground/7 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring active:scale-95 md:hidden"
        aria-expanded={historyOpen}
        aria-controls="geschiedenis-sheet"
        onclick={onOpenHistory}
      >
        <MenuIcon class="size-[19px]" aria-hidden="true" />
        <span class="sr-only">Geschiedenis</span>
      </button>
    {/if}
    <h1
      id="gesprek-kop"
      class="min-w-0 flex-1 truncate pl-1 text-sm font-bold md:pl-3"
    >
      {title}
    </h1>
    <p class="hidden shrink-0 pr-3 text-xs text-muted-foreground sm:block">
      Peildatum
      <span class="font-bold text-foreground"
        >{formatLongDate(chat.peildatum)}</span
      >
    </p>
    {#if onOpenSources}
      <button
        type="button"
        class="grid size-[38px] shrink-0 place-items-center rounded-full hover:bg-foreground/7 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring active:scale-95 md:hidden"
        aria-expanded={sourcesOpen}
        aria-controls="bronnen-sheet"
        onclick={onOpenSources}
      >
        <LibraryIcon class="size-[19px]" aria-hidden="true" />
        <span class="sr-only">Bronnen</span>
      </button>
    {/if}
  </header>

  <dialog
    bind:this={consentDialog}
    aria-labelledby="cloud-consent-title"
    aria-describedby="cloud-consent-copy"
    oncancel={cancelCloudChoice}
    class="m-auto w-[min(90vw,30rem)] rounded-card bg-card p-0 text-foreground shadow-lift-strong ring-1 ring-hair ring-inset backdrop:bg-[rgb(20_20_24/0.32)] backdrop:backdrop-blur-[2px]"
  >
    <div class="space-y-5 p-6">
      <div class="space-y-2">
        <h2
          id="cloud-consent-title"
          class="text-xl font-extrabold tracking-tight"
        >
          Cloud (EU) gebruiken?
        </h2>
        <p
          id="cloud-consent-copy"
          class="leading-relaxed text-muted-foreground"
        >
          Uw vraag en de gevonden bronnen worden verwerkt door {chat.cloudProcessor ??
            "de ingestelde EU-cloudaanbieder"}. Geen uploads.
        </p>
      </div>
      <div class="flex flex-wrap justify-end gap-2">
        <button
          type="button"
          class="min-h-10 rounded-full px-4 text-sm font-bold hover:bg-foreground/6 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          onclick={() => cancelCloudChoice()}
        >
          Annuleren
        </button>
        <button
          type="button"
          class="min-h-10 rounded-full bg-primary px-4 text-sm font-bold text-primary-foreground hover:bg-primary/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          onclick={() => void confirmCloudChoice()}
        >
          Akkoord en doorgaan
        </button>
      </div>
    </div>
  </dialog>

  {#if chat.turns.length === 0}
    <div class="flex min-h-0 flex-1 overflow-y-auto">
      <section
        class="mx-auto my-auto w-[min(47.5rem,calc(100%-1.5rem))] py-[6vh] md:w-[min(47.5rem,calc(100%-3rem))]"
        aria-label="Welkom"
      >
        <p
          class="mb-4 inline-block rounded-full bg-foreground/6 px-3 py-1 text-[11px] font-semibold tracking-[0.14em] text-muted-foreground uppercase"
        >
          Peildatum {formatLongDate(chat.peildatum)}
        </p>
        <div
          class="text-[clamp(2.5rem,5.5vw,4.25rem)] leading-[0.95] font-extrabold tracking-[-0.045em]"
        >
          <DropTitle text="Waar staat dat in de wet?" />
        </div>
        <p class="mt-4 mb-7 max-w-[36rem] text-[17px] text-muted-foreground">
          Vraag naar Nederlandse wetten en regels. Wetvia zoekt in officiële
          bronnen en laat zien waar het staat.
        </p>

        <h3
          class="mb-2 text-xs font-semibold tracking-[0.08em] text-muted-foreground uppercase"
        >
          Probeer bijvoorbeeld
        </h3>
        <ul class="flex flex-wrap gap-2">
          {#each STARTER_QUESTIONS as starter (starter.question)}
            <li>
              <button
                type="button"
                class="inline-flex min-h-9 items-center gap-2 rounded-[1.25rem] bg-card px-3.5 py-1.5 text-left text-[13px] font-semibold shadow-[inset_0_0_0_1px_var(--hair)] hover:shadow-[inset_0_0_0_1px_var(--input)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                onclick={() => useStarter(starter.question)}
              >
                {starter.question}
                <span
                  class="font-medium whitespace-nowrap text-muted-foreground"
                >
                  {starter.article}
                  <abbr title={starter.lawTitle} class="no-underline"
                    >{starter.law}</abbr
                  >
                </span>
              </button>
            </li>
          {/each}
        </ul>
      </section>
    </div>
  {:else}
    <div
      bind:this={transcript}
      class="relative min-h-0 flex-1 overflow-y-auto px-1.5 pt-6 pb-4 md:px-6"
      role="log"
      aria-label="Gesprek"
      aria-live="polite"
      aria-relevant="additions text"
    >
      {#each chat.turns as turn (turn.id)}
        <article
          class="mx-auto max-w-[47.5rem] pb-8"
          aria-labelledby={`vraag-${turn.id}`}
        >
          <div class="flex justify-end">
            <div
              class="max-w-[min(35rem,85%)] rounded-[22px_22px_6px_22px] bg-foreground px-[18px] py-[13px] text-background"
            >
              <h2 id={`vraag-${turn.id}`} class="sr-only">Uw vraag</h2>
              <p class="break-words whitespace-pre-wrap">{turn.question}</p>
            </div>
          </div>

          <div class="mt-5 grid grid-cols-[34px_minmax(0,1fr)] gap-3.5">
            <span
              class="grid size-[34px] place-items-center rounded-full bg-card text-primary shadow-[0_0_0_5px_color-mix(in_srgb,var(--primary)_14%,transparent)]"
              aria-hidden="true"
            >
              <WetviaLogo size={22} />
            </span>
            <div class="min-w-0 pt-1.5">
              {#if turn.status === "pending"}
                <p class="text-muted-foreground" role="status">
                  Bronnen worden gezocht…
                </p>
              {:else if turn.errorMessage}
                <p
                  class="rounded-panel bg-destructive/12 px-4 py-3 text-sm font-semibold text-destructive"
                  role="alert"
                >
                  {turn.errorMessage}
                </p>
              {:else if turn.answer}
                <AnswerCard
                  {turn}
                  onSourceSelect={(chunkId) => onSourceSelect(turn.id, chunkId)}
                />
              {/if}
            </div>
          </div>
        </article>
      {/each}
    </div>
  {/if}

  <form
    class="shrink-0 pt-2"
    onsubmit={submit}
    aria-label="Stel een vraag"
    aria-busy={!chat.ready}
  >
    <div class="mx-auto w-full max-w-[47.5rem]">
      {#if chat.notice}
        <p
          class="mb-2 rounded-panel bg-destructive/12 px-4 py-2 text-sm font-semibold text-destructive"
          role="alert"
        >
          {chat.notice}
        </p>
      {/if}
      <div
        class="grid gap-2 rounded-card bg-card pt-3 pr-3 pb-2.5 pl-[18px] shadow-[inset_0_0_0_1px_var(--hair),var(--lift-strong)] transition-shadow duration-300 focus-within:shadow-[inset_0_0_0_1.5px_var(--ring),var(--lift-strong)]"
      >
        <label class="sr-only" for="vraag-invoer">Stel een vraag</label>
        <textarea
          bind:this={textarea}
          id="vraag-invoer"
          bind:value={chat.draft}
          rows="1"
          maxlength="2000"
          placeholder="Stel uw vraag in gewone taal"
          class="block [field-sizing:content] max-h-40 min-h-9 w-full resize-none bg-transparent pt-2 pb-1 text-base font-medium outline-none placeholder:text-muted-foreground focus-visible:outline-none"
          aria-describedby="vraag-hint wetvia-voetnoot"
          onkeydown={handleKeydown}></textarea>
        <p id="vraag-hint" class="sr-only">
          Enter verstuurt, Shift+Enter maakt een nieuwe regel.
        </p>
        <div class="flex items-center gap-2">
          <div
            class="inline-flex shrink-0 rounded-full bg-foreground/5 p-0.5"
            role="group"
            aria-label="Verwerkingsmodus"
          >
            <button
              type="button"
              class={`${modeButton} ${chat.activeMode === "local" ? "bg-card text-foreground shadow-lift" : "text-muted-foreground hover:text-foreground disabled:hover:text-muted-foreground"}`}
              aria-pressed={chat.activeMode === "local"}
              aria-describedby={chat.localAvailable === false
                ? "local-status"
                : undefined}
              disabled={chat.localAvailable === false || chat.sending}
              onclick={() => void chooseMode("local")}
            >
              <LockIcon class="size-3.5" aria-hidden="true" />
              Lokaal
            </button>
            <button
              type="button"
              class={`${modeButton} ${chat.activeMode === "cloud" ? "bg-card text-foreground shadow-lift" : "text-muted-foreground hover:text-foreground disabled:hover:text-muted-foreground"}`}
              aria-pressed={chat.activeMode === "cloud"}
              aria-describedby={chat.cloudAvailable !== true
                ? "cloud-status"
                : undefined}
              disabled={chat.cloudAvailable !== true || chat.sending}
              onclick={() => void chooseMode("cloud")}
            >
              <CloudIcon class="size-3.5" aria-hidden="true" />
              Cloud (EU)
            </button>
          </div>
          <div class="min-w-0 flex-1 text-xs text-muted-foreground">
            {#if chat.localAvailable === false}
              <span
                id="local-status"
                class="sr-only sm:not-sr-only"
                role="status"
              >
                Lokaal is niet geconfigureerd.
              </span>
            {/if}
            {#if chat.cloudAvailable !== true}
              <span
                id="cloud-status"
                class="sr-only sm:not-sr-only"
                role="status"
              >
                {chat.modeAvailabilityStatus === "loading"
                  ? "Beschikbaarheid van modi laden…"
                  : chat.modeAvailabilityStatus === "error"
                    ? "Beschikbaarheid van modi kon niet worden opgehaald."
                    : "Cloud (EU) is niet geconfigureerd."}
              </span>
            {/if}
          </div>
          {#if chat.sending}
            <button
              type="button"
              class="grid size-10 shrink-0 place-items-center rounded-full bg-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
              onclick={() => chat.cancel()}
            >
              <span class="size-3 rounded-[3px] bg-card" aria-hidden="true"
              ></span>
              <span class="sr-only">Stop</span>
            </button>
          {/if}
          <button
            type="submit"
            class="grid size-10 shrink-0 place-items-center rounded-full bg-primary text-primary-foreground transition-[transform,opacity] duration-300 ease-[cubic-bezier(0.34,1.56,0.64,1)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring hover:enabled:scale-105 disabled:cursor-default disabled:opacity-30"
            disabled={!chat.ready ||
              chat.sending ||
              !chat.draft.trim() ||
              chat.activeModeAvailable === false ||
              (chat.activeMode === "cloud" && chat.cloudAvailable !== true)}
          >
            <ArrowUpIcon class="size-5" aria-hidden="true" />
            <span class="sr-only">Verstuur</span>
          </button>
        </div>
      </div>
      <p
        id="wetvia-voetnoot"
        class="mt-2 text-center text-xs leading-relaxed text-muted-foreground"
      >
        Wetvia geeft juridische informatie, geen advies. Controleer altijd de
        bron. U praat met een AI-systeem.
      </p>
    </div>
  </form>
</section>
