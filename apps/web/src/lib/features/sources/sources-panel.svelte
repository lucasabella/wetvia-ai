<script lang="ts">
  import ExternalLinkIcon from "@lucide/svelte/icons/external-link";
  import { SourcesStore, formatValidity, sourceBadge } from "./sources.svelte";

  let {
    sources,
    labelledBy,
    idPrefix = "",
  }: {
    sources: SourcesStore;
    labelledBy: string;
    idPrefix?: string;
  } = $props();

  $effect(() => {
    void sources.selectionRevision;
    const chunkId = sources.selectedChunkId;
    if (!chunkId) {
      return;
    }

    const item = document.getElementById(sourceElementId(idPrefix, chunkId));
    if (!item) {
      return;
    }

    const reducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    item.scrollIntoView({
      behavior: reducedMotion ? "auto" : "smooth",
      block: "nearest",
    });
    item.focus({ preventScroll: true });
  });

  function sourceElementId(prefix: string, chunkId: string): string {
    return `${prefix}bron-${chunkId}`;
  }
</script>

<div
  class="min-h-0 flex-1 overflow-y-auto px-5 pt-1 pb-6"
  role="region"
  aria-labelledby={labelledBy}
>
  <p class="sr-only" aria-live="polite">
    {sources.items.length}
    {sources.items.length === 1 ? "bron" : "bronnen"}
  </p>

  {#if sources.items.length === 0}
    <p class="max-w-[26ch] pt-4 text-sm leading-relaxed text-muted-foreground">
      Hier staan straks de wetsartikelen waar het antwoord op steunt.
    </p>
  {:else}
    {#each sources.items as source (source.chunk_id)}
      {@const badge = sourceBadge(source.metadata)}
      {@const selected = sources.selectedChunkId === source.chunk_id}
      <article
        id={sourceElementId(idPrefix, source.chunk_id)}
        tabindex="-1"
        aria-current={selected ? "true" : undefined}
        aria-labelledby={`${idPrefix}bron-kop-${source.chunk_id}`}
        class={`-mx-3 space-y-3 border-l-2 px-3 py-4 outline-none not-last:border-b not-last:border-b-lijn focus-visible:ring-2 focus-visible:ring-ring ${
          selected ? "border-l-primary bg-background" : "border-l-transparent"
        }`}
      >
        <div class="flex items-start justify-between gap-3">
          <h3 id={`${idPrefix}bron-kop-${source.chunk_id}`} class="min-w-0">
            <span class="sr-only">Bron {source.label}: </span>
            <span
              class="block text-xs font-bold break-words text-muted-foreground"
              >{source.metadata.regeling_titel}</span
            >
            <span
              class="mt-0.5 block font-serif text-[1.375rem] leading-tight font-semibold text-primary"
            >
              Artikel {source.metadata.artikel}
            </span>
          </h3>
          <span
            class={`mt-0.5 shrink-0 rounded-sm px-1.5 py-0.5 text-xs font-bold ${badge.className}`}
          >
            {badge.label}
          </span>
        </div>

        {#if source.metadata.lid || source.metadata.onderdeel}
          <p class="-mt-2 text-xs text-muted-foreground">
            {#if source.metadata.lid}lid {source.metadata
                .lid}{/if}{#if source.metadata.lid && source.metadata.onderdeel},
            {/if}{#if source.metadata.onderdeel}onderdeel {source.metadata
                .onderdeel}{/if}
          </p>
        {/if}

        <blockquote
          class="max-h-64 overflow-y-auto [mask-image:linear-gradient(to_bottom,#000_calc(100%-1.5rem),transparent)] pb-6 font-serif text-[0.9375rem] leading-[1.7] whitespace-pre-wrap"
        >
          {source.tekst}
        </blockquote>

        <div class="space-y-1">
          <p class="text-xs text-muted-foreground">
            {formatValidity(source.metadata)}
          </p>
          {#if source.metadata.kop_pad}
            <p class="line-clamp-2 text-xs text-muted-foreground">
              {source.metadata.kop_pad}
            </p>
          {/if}
        </div>
        <!-- eslint-disable svelte/no-navigation-without-resolve -->
        <a
          href={source.metadata.bron_url}
          target="_blank"
          rel="noopener noreferrer"
          class="inline-flex min-h-6 items-center gap-1 text-sm font-semibold text-primary underline underline-offset-4"
        >
          Bekijk op wetten.overheid.nl
          <ExternalLinkIcon class="size-3.5" aria-hidden="true" />
          <span class="sr-only"> (opent in een nieuw tabblad)</span>
        </a>
        <!-- eslint-enable svelte/no-navigation-without-resolve -->
      </article>
    {/each}
  {/if}
</div>
