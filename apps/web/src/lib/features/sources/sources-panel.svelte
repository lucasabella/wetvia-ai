<script lang="ts">
  import ExternalLinkIcon from "@lucide/svelte/icons/external-link";
  import { SvelteSet } from "svelte/reactivity";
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

  const LONG_TEXT = 420;
  const expanded = new SvelteSet<string>();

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
  class="min-h-0 flex-1 space-y-2 overflow-y-auto px-2.5 pb-2.5"
  role="region"
  aria-labelledby={labelledBy}
>
  <p class="sr-only" aria-live="polite">
    {sources.items.length}
    {sources.items.length === 1 ? "bron" : "bronnen"}
  </p>

  {#if sources.items.length === 0}
    <p class="mx-2 max-w-[28ch] text-sm leading-relaxed text-muted-foreground">
      Hier staan straks de wetsartikelen waar het antwoord op steunt.
    </p>
  {:else}
    {#each sources.items as source (source.chunk_id)}
      {@const badge = sourceBadge(source.metadata)}
      {@const selected = sources.selectedChunkId === source.chunk_id}
      {@const long = source.tekst.length > LONG_TEXT}
      {@const open = expanded.has(source.chunk_id)}
      <article
        id={sourceElementId(idPrefix, source.chunk_id)}
        tabindex="-1"
        aria-current={selected ? "true" : undefined}
        aria-labelledby={`${idPrefix}bron-kop-${source.chunk_id}`}
        class={`space-y-2 rounded-panel p-3 transition-[background-color,box-shadow] duration-200 outline-none focus-visible:ring-2 focus-visible:ring-ring ${
          selected
            ? "bg-card shadow-[inset_0_0_0_1.5px_var(--ring)]"
            : "bg-card shadow-[inset_0_0_0_1px_var(--hair)]"
        }`}
      >
        <div class="flex items-start justify-between gap-3">
          <h3 id={`${idPrefix}bron-kop-${source.chunk_id}`} class="min-w-0">
            <span class="sr-only">Bron {source.label}: </span>
            <span
              class="block text-xs font-semibold break-words text-muted-foreground"
              >{source.metadata.regeling_titel}</span
            >
            <span
              class="mt-0.5 block text-base leading-tight font-extrabold tracking-tight"
            >
              Artikel {source.metadata.artikel}
            </span>
          </h3>
          <span
            class={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-bold ${badge.className}`}
          >
            {badge.label}
          </span>
        </div>

        {#if source.metadata.lid || source.metadata.onderdeel}
          <p class="-mt-1.5 text-xs text-muted-foreground">
            {#if source.metadata.lid}lid {source.metadata
                .lid}{/if}{#if source.metadata.lid && source.metadata.onderdeel},
            {/if}{#if source.metadata.onderdeel}onderdeel {source.metadata
                .onderdeel}{/if}
          </p>
        {/if}

        <blockquote
          id={`${idPrefix}wettekst-${source.chunk_id}`}
          class={`font-serif text-[13.5px] leading-[1.55] whitespace-pre-wrap ${
            long && !open
              ? "max-h-40 overflow-hidden [mask-image:linear-gradient(to_bottom,#000_60%,transparent)]"
              : ""
          }`}
        >
          {source.tekst}
        </blockquote>
        {#if long}
          <button
            type="button"
            class="-mt-1 min-h-6 rounded-full text-[13px] font-bold text-accent-strong hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            aria-expanded={open}
            aria-controls={`${idPrefix}wettekst-${source.chunk_id}`}
            onclick={() =>
              open
                ? expanded.delete(source.chunk_id)
                : expanded.add(source.chunk_id)}
          >
            {open ? "Toon minder" : "Toon hele artikel"}
          </button>
        {/if}

        <p class="text-xs text-muted-foreground">
          {formatValidity(source.metadata)}
        </p>
        {#if source.metadata.kop_pad}
          <p class="-mt-1.5 line-clamp-2 text-xs text-muted-foreground">
            {source.metadata.kop_pad}
          </p>
        {/if}
        <!-- eslint-disable svelte/no-navigation-without-resolve -->
        <a
          href={source.metadata.bron_url}
          target="_blank"
          rel="noopener noreferrer"
          class="inline-flex min-h-6 items-center gap-1 text-[13px] font-bold text-accent-strong underline decoration-1 underline-offset-[3px]"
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
