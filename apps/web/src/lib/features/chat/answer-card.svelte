<script lang="ts">
  import ExternalLinkIcon from "@lucide/svelte/icons/external-link";
  import { citedSources, formatAnswerDate, type ChatTurn } from "./chat.svelte";

  let {
    turn,
    onSourceSelect,
  }: {
    turn: ChatTurn;
    onSourceSelect: (chunkId: string) => void;
  } = $props();

  const frame = $derived.by(() => {
    if (turn.answer?.status === "onzeker") {
      return "rounded-panel border border-dotted border-wetvia-warning/70 bg-wetvia-warning-bg px-4 py-3.5";
    }
    if (turn.answer?.status === "buiten_scope") {
      return "rounded-panel bg-foreground/5 px-4 py-3.5";
    }
    return "";
  });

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
    class={`space-y-3.5 text-[15px] leading-[1.55] ${frame}`}
    aria-label={turn.answer.status === "onzeker"
      ? "Onzeker antwoord"
      : turn.answer.status === "buiten_scope"
        ? "Vraag buiten onderwerp"
        : "Antwoord"}
  >
    {#if turn.answer.status === "onzeker"}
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
                <summary class="cursor-pointer font-medium text-primary"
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

    {#if turn.answer.vervolgstappen.length > 0}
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

    <p class="text-xs text-muted-foreground">
      Peildatum: {formatAnswerDate(turn.answer.peildatum)}
    </p>
  </section>
{/if}
