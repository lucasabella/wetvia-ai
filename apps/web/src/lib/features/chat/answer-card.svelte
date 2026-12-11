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
      return "border-l-2 border-dotted border-wetvia-warning bg-wetvia-warning-bg/60 py-4 pr-4 pl-5 text-foreground dark:bg-wetvia-warning/10";
    }
    if (turn.answer?.status === "buiten_scope") {
      return "border-l-2 border-lijn py-1 pl-5";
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
    class={`space-y-5 ${frame}`}
    aria-label={turn.answer.status === "onzeker"
      ? "Onzeker antwoord"
      : turn.answer.status === "buiten_scope"
        ? "Vraag buiten onderwerp"
        : "Antwoord"}
  >
    {#if turn.answer.status === "onzeker"}
      <div class="space-y-1">
        <p class="font-bold">Dit weet ik niet zeker.</p>
        <p class="text-sm leading-relaxed">
          Ik kan dit niet met zekerheid zeggen op basis van de bronnen die ik
          heb.
        </p>
      </div>
    {:else if turn.answer.status === "buiten_scope"}
      <p class="font-bold">Buiten onderwerp</p>
    {/if}

    <p class="text-[1.0625rem] leading-relaxed">{turn.answer.samenvatting}</p>

    {#if turn.answer.status === "buiten_scope"}
      <p class="text-sm leading-relaxed">
        Voor meer informatie kunt u het Juridisch Loket of uw gemeente
        raadplegen.
      </p>
    {/if}

    {#if turn.answer.punten.length > 0}
      <ul
        class="list-disc space-y-2.5 pl-5 leading-relaxed marker:text-muted-foreground"
      >
        {#each turn.answer.punten as point, pointIndex (`${pointIndex}-${point.tekst}`)}
          <li class="pl-1">
            {point.tekst}
            {#each citedSources(turn.sources, point.bron_ids) as source (source.chunk_id)}
              <button
                type="button"
                class="ml-1 inline-flex min-h-6 items-baseline rounded-sm px-1 font-serif text-[0.9375rem] whitespace-nowrap text-primary underline decoration-primary/40 decoration-dotted underline-offset-4 hover:bg-accent hover:decoration-solid focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring"
                onclick={() => onSourceSelect(source.chunk_id)}
              >
                <span class="sr-only">Toon bron {source.label}:</span>
                {articleLabel(source.metadata.artikel, source.metadata.lid)}
              </button>
            {/each}
          </li>
        {/each}
      </ul>
    {/if}

    {#if turn.answer.voorbehouden.length > 0}
      <section aria-labelledby={`voorbehouden-${turn.id}`}>
        <h3 id={`voorbehouden-${turn.id}`} class="mb-1.5 text-sm font-bold">
          Voorbehouden
        </h3>
        <ul
          class="list-disc space-y-1 pl-5 text-sm leading-relaxed marker:text-muted-foreground"
        >
          {#each turn.answer.voorbehouden as caveat, caveatIndex (`${turn.id}-caveat-${caveatIndex}`)}
            <li class="pl-1">{caveat}</li>
          {/each}
        </ul>
      </section>
    {/if}

    {#if turn.answer.vervolgstappen.length > 0}
      <section aria-labelledby={`vervolgstappen-${turn.id}`}>
        <h3 id={`vervolgstappen-${turn.id}`} class="mb-1.5 text-sm font-bold">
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
                class="font-semibold text-primary underline underline-offset-4"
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
