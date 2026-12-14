<script lang="ts">
  import CheckIcon from "@lucide/svelte/icons/check";
  import CopyIcon from "@lucide/svelte/icons/copy";
  import ExternalLinkIcon from "@lucide/svelte/icons/external-link";
  import { citedSources, formatAnswerDate, type ChatTurn } from "./chat.svelte";
  import ToolResult from "./tool-result.svelte";

  let {
    turn,
    onSourceSelect,
  }: {
    turn: ChatTurn;
    onSourceSelect: (chunkId: string) => void;
  } = $props();

  let copied = $state(false);

  // Without cited points the sources are only reachable from here.
  const consulted = $derived(
    turn.answer?.status === "onzeker" &&
      turn.answer.punten.every(
        (point) => citedSources(turn.sources, point.bron_ids).length === 0,
      )
      ? turn.sources
      : [],
  );

  // A lookup result is not a legal answer, so it is not framed as uncertain.
  const lookup = $derived(turn.result !== undefined);

  const frame = $derived.by(() => {
    if (lookup) {
      return "";
    }
    if (turn.answer?.status === "onzeker") {
      return "rounded-panel border border-dotted border-wetvia-warning/70 bg-wetvia-warning-bg px-4 py-3.5";
    }
    if (turn.answer?.status === "buiten_scope") {
      return "rounded-panel bg-card px-4 py-3.5 shadow-card";
    }
    return "";
  });

  async function copyAnswer(): Promise<void> {
    const answer = turn.answer;
    if (!answer) {
      return;
    }
    const points = answer.punten.map((point) => {
      const refs = citedSources(turn.sources, point.bron_ids)
        .map(
          (source) =>
            `${source.metadata.regeling_titel}, ${articleLabel(source.metadata.artikel, source.metadata.lid)}`,
        )
        .join("; ");
      return refs ? `- ${point.tekst} (${refs})` : `- ${point.tekst}`;
    });
    const caveats = answer.voorbehouden.map((caveat) => `- ${caveat}`);
    const text = [
      answer.samenvatting,
      ...points,
      ...(caveats.length > 0 ? ["", "Voorbehouden:", ...caveats] : []),
      "",
      `Peildatum: ${formatAnswerDate(answer.peildatum)}`,
    ].join("\n");
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      return;
    }
    copied = true;
    setTimeout(() => (copied = false), 2000);
  }

  // Keep the external-link icon on the same line as the last word.
  function leadingWords(text: string): string {
    return text.slice(0, text.trimEnd().lastIndexOf(" ") + 1);
  }

  function lastWord(text: string): string {
    return text.trimEnd().slice(text.trimEnd().lastIndexOf(" ") + 1);
  }

  function articleLabel(
    artikel: string,
    lid: string | null | undefined,
  ): string {
    return lid ? `art. ${artikel} lid ${lid}` : `art. ${artikel}`;
  }
</script>

{#if turn.answer}
  <section
    class={`space-y-3 text-[15.5px] leading-[1.6] ${frame}`}
    aria-label={lookup
      ? "Resultaat"
      : turn.answer.status === "onzeker"
        ? "Onzeker antwoord"
        : turn.answer.status === "buiten_scope"
          ? "Vraag buiten onderwerp"
          : "Antwoord"}
  >
    {#if lookup}
      <p class="font-extrabold">Opgezocht in officiële bronnen</p>
    {:else if turn.answer.status === "onzeker"}
      <p class="font-extrabold">Dit weet ik niet zeker.</p>
    {:else if turn.answer.status === "buiten_scope"}
      <p class="font-extrabold">Buiten onderwerp</p>
    {/if}

    <p>{turn.answer.samenvatting}</p>

    {#if turn.answer.status === "buiten_scope"}
      <p class="text-sm leading-relaxed">
        Voor meer informatie kunt u het Juridisch Loket of uw gemeente
        raadplegen.
      </p>
    {/if}

    {#if turn.answer.punten.length > 0}
      <ul class="list-disc space-y-1.5 pl-5 marker:text-muted-foreground">
        {#each turn.answer.punten as point, pointIndex (`${pointIndex}-${point.tekst}`)}
          <li class="pl-1">
            {point.tekst}
            {#each citedSources(turn.sources, point.bron_ids) as source (source.chunk_id)}
              <button
                type="button"
                class="ml-1 inline-flex min-h-6 items-center rounded-full bg-primary/10 px-2 align-[0.0625rem] text-[13px] leading-none font-bold whitespace-nowrap text-accent-strong transition-colors hover:bg-primary/20 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring"
                onclick={() => onSourceSelect(source.chunk_id)}
              >
                <span class="sr-only">Toon bron {source.label}:</span>
                {articleLabel(source.metadata.artikel, source.metadata.lid)}
              </button>
            {/each}
            {#each (turn.answer.bewijs ?? []).filter((item) => item.punt_index === pointIndex && point.bron_ids.includes(item.bron_id)) as item, i (i)}
              <details class="w-full pl-4 text-sm">
                <summary class="cursor-pointer font-semibold text-accent-strong"
                  >Bekijk gecontroleerd citaat {i + 1}</summary
                >
                <blockquote class="mt-2 border-l-2 border-primary/40 pl-3">
                  {item.citaat}
                </blockquote>
                <button
                  class="underline"
                  onclick={() => onSourceSelect(item.bron_id)}
                  >Lees de hele passage</button
                >
              </details>
            {/each}
          </li>
        {/each}
      </ul>
    {/if}

    {#if turn.result}
      <ToolResult result={turn.result} turnId={turn.id} />
    {/if}

    {#if consulted.length > 0}
      <section aria-labelledby={`bekeken-${turn.id}`}>
        <h3
          id={`bekeken-${turn.id}`}
          class="mb-1.5 text-[13px] font-bold text-muted-foreground"
        >
          Bekeken bronnen
        </h3>
        <ul class="flex flex-wrap gap-1.5">
          {#each consulted as source (source.chunk_id)}
            <li>
              <button
                type="button"
                class="inline-flex min-h-7 items-center rounded-full bg-card px-2.5 text-left text-[13px] leading-tight font-semibold text-accent-strong shadow-[inset_0_0_0_1px_var(--hair)] transition-colors hover:bg-accent-soft focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring"
                onclick={() => onSourceSelect(source.chunk_id)}
              >
                <span class="sr-only">Toon bron {source.label}:</span>
                {source.metadata.regeling_titel},
                {articleLabel(source.metadata.artikel, source.metadata.lid)}
              </button>
            </li>
          {/each}
        </ul>
      </section>
    {/if}

    {#if turn.answer.voorbehouden.length > 0}
      <section aria-labelledby={`voorbehouden-${turn.id}`}>
        <h3
          id={`voorbehouden-${turn.id}`}
          class="mb-1 text-[13px] font-bold text-muted-foreground"
        >
          Voorbehouden
        </h3>
        <ul
          class="list-disc space-y-1 pl-5 text-sm marker:text-muted-foreground"
        >
          {#each turn.answer.voorbehouden as caveat, caveatIndex (`${turn.id}-caveat-${caveatIndex}`)}
            <li class="pl-1">{caveat}</li>
          {/each}
        </ul>
      </section>
    {/if}

    {#if turn.answer.vervolgstappen.length > 0 && !lookup}
      <section aria-labelledby={`vervolgstappen-${turn.id}`}>
        <h3
          id={`vervolgstappen-${turn.id}`}
          class="mb-1 text-[13px] font-bold text-muted-foreground"
        >
          Vervolgstappen
        </h3>
        <ul class="space-y-1 text-sm leading-relaxed">
          {#each turn.answer.vervolgstappen as step, stepIndex (`${turn.id}-step-${stepIndex}`)}
            <li>
              <!-- eslint-disable svelte/no-navigation-without-resolve -->
              <a
                href={step.url}
                target="_blank"
                rel="noopener noreferrer"
                class="font-bold text-accent-strong underline decoration-1 underline-offset-[3px]"
              >
                {leadingWords(step.tekst)}<span class="whitespace-nowrap"
                  >{lastWord(step.tekst)}<ExternalLinkIcon
                    class="ml-1 inline size-3.5 align-[-0.125em]"
                    aria-hidden="true"
                  /></span
                >
                <span class="sr-only"> (opent in een nieuw tabblad)</span>
              </a>
              <!-- eslint-enable svelte/no-navigation-without-resolve -->
            </li>
          {/each}
        </ul>
      </section>
    {/if}

    <div
      class={`flex flex-wrap items-center gap-x-2 gap-y-1 ${frame ? "-ml-1" : "-ml-3"}`}
    >
      <button
        type="button"
        class="inline-flex min-h-[29px] items-center gap-[7px] rounded-full px-3 text-[12.5px] font-[650] text-muted-foreground transition-colors hover:bg-foreground/6 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        onclick={() => void copyAnswer()}
      >
        {#if copied}
          <CheckIcon class="size-3.5" aria-hidden="true" />
          Gekopieerd
        {:else}
          <CopyIcon class="size-3.5" aria-hidden="true" />
          Kopieer
        {/if}
      </button>
      <p class="text-xs text-muted-foreground">
        Peildatum: {formatAnswerDate(turn.answer.peildatum)}
      </p>
    </div>
  </section>
{/if}
