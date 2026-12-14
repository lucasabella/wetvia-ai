<script lang="ts">
  import ExternalLinkIcon from "@lucide/svelte/icons/external-link";
  import { formatAnswerDate, type ToolResult } from "./chat.svelte";

  let { result, turnId }: { result: ToolResult; turnId: string } = $props();

  const quote =
    "mt-2 border-l-2 border-primary/30 pl-3 font-serif text-sm leading-relaxed";
  const summary =
    "cursor-pointer text-[13px] font-semibold text-accent-strong select-none";
  const card = "rounded-panel bg-card px-4 py-3 shadow-card";
</script>

{#snippet link(url: string, text: string)}
  <!-- External official sources are opened as-is. -->
  <!-- eslint-disable svelte/no-navigation-without-resolve -->
  <a
    href={url}
    target="_blank"
    rel="noopener noreferrer"
    class="inline-flex items-center gap-1 text-[13px] font-bold text-accent-strong underline decoration-1 underline-offset-[3px]"
  >
    {text}<ExternalLinkIcon class="size-3.5" aria-hidden="true" />
    <span class="sr-only"> (opent in een nieuw tabblad)</span>
  </a>
  <!-- eslint-enable svelte/no-navigation-without-resolve -->
{/snippet}

{#if result.stappenplan}
  {@const plan = result.stappenplan}
  <section class="space-y-3" aria-labelledby={`stappen-${turnId}`}>
    <h3 id={`stappen-${turnId}`} class="sr-only">Stappen</h3>
    <p class="rounded-panel bg-wetvia-warning-bg px-4 py-3 text-sm">
      {plan.aandachtspunt}
    </p>
    {#if plan.loket}
      {@render link(plan.loket, "Open het officiële loket")}
    {/if}
    <ol class="space-y-2">
      {#each plan.stappen as step, index (step.id)}
        <li class={card}>
          <p class="text-[15px]">
            <span class="font-bold">{index + 1}.</span>
            {#if step.document}<span class="font-bold">{step.document}:</span
              >{/if}
            {step.actie}
          </p>
          <details class="mt-1.5">
            <summary class={summary}>Bron en citaat</summary>
            <blockquote class={quote}>{step.citaat}</blockquote>
            <p class="mt-2">{@render link(step.bron, "Bekijk de bron")}</p>
          </details>
        </li>
      {/each}
    </ol>
    <p class="text-xs text-muted-foreground">
      Stappen nagezien op {formatAnswerDate(plan.gecontroleerd_op)}.
    </p>
  </section>
{/if}

{#if result.documenten}
  {@const review = result.documenten}
  <section class="space-y-3" aria-labelledby={`documenten-${turnId}`}>
    <h3 id={`documenten-${turnId}`} class="sr-only">Controlepunten</h3>
    <p class="text-sm">{review.toelichting}</p>
    {#if review.selectie.ontbrekende_artikelen.length > 0}
      <p
        class="rounded-panel bg-destructive/10 px-4 py-3 text-sm font-semibold text-destructive"
      >
        Ontbrekende artikelen: {review.selectie.ontbrekende_artikelen.join(
          ", ",
        )}
      </p>
    {/if}
    <ol class="space-y-2">
      {#each review.punten as point (point.id)}
        {@const source = review.selectie.bronnen.find(
          (item) => item.chunk_id === point.bron_id,
        )}
        <li class={card}>
          <p class="text-[15px]">{point.actie}</p>
          <details class="mt-1.5">
            <summary class={summary}
              >Artikel {point.artikel} · lees het citaat</summary
            >
            <blockquote class={quote}>{point.citaat}</blockquote>
            {#if source}
              <p class="mt-2">
                {@render link(
                  source.metadata.bron_url,
                  source.metadata.regeling_titel,
                )}
              </p>
            {/if}
          </details>
        </li>
      {/each}
    </ol>
  </section>
{/if}

{#if result.lokale_regels}
  {@const local = result.lokale_regels}
  <section class="space-y-2" aria-labelledby={`lokaal-${turnId}`}>
    <h3
      id={`lokaal-${turnId}`}
      class="text-[13px] font-bold text-muted-foreground"
    >
      Plaatselijke regels in {local.gemeente}
    </h3>
    <ul class="space-y-2">
      {#each local.treffers as hit, index (`${hit.bron.identifier}-${index}`)}
        <li class={card}>
          <p class="text-[15px] font-bold">{hit.kop}</p>
          <p class="text-xs text-muted-foreground">{hit.bron.titel}</p>
          <p class="mt-1.5 line-clamp-4 font-serif text-sm leading-relaxed">
            {hit.tekst}
          </p>
          <p class="mt-2">{@render link(hit.bron.url, "Lees de regeling")}</p>
        </li>
      {/each}
    </ul>
  </section>
{/if}

{#if result.loketten}
  {@const services = result.loketten}
  <section class="space-y-2" aria-labelledby={`loketten-${turnId}`}>
    <h3
      id={`loketten-${turnId}`}
      class="text-[13px] font-bold text-muted-foreground"
    >
      Loketpagina's{services.gemeente ? ` van ${services.gemeente}` : ""}
    </h3>
    <ul class="space-y-2">
      {#each services.loketten as service, index (`${service.url}-${index}`)}
        <li class={card}>
          <p class="text-[15px] font-bold">{service.titel}</p>
          <p class="text-xs text-muted-foreground">
            {service.organisatie}, {service.soort}
          </p>
          {#if service.omschrijving}
            <p class="mt-1.5 line-clamp-3 text-sm leading-relaxed">
              {service.omschrijving}
            </p>
          {/if}
          <p class="mt-2">{@render link(service.url, "Open de loketpagina")}</p>
        </li>
      {/each}
    </ul>
  </section>
{/if}
