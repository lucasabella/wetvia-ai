<script lang="ts">
  import { tick } from "svelte";
  import {
    caption,
    connections,
    snapshot,
    type Graph,
    type Item,
    type Watch,
  } from "./dossier";
  import { formatAnswerDate } from "./chat.svelte";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  import Network from "@lucide/svelte/icons/network";
  import History from "@lucide/svelte/icons/history";

  let {
    graph,
    initial,
    watch,
    save,
    select,
    refresh,
  }: {
    graph: Graph;
    initial: string;
    watch?: Watch;
    save: (basis: string, next?: Watch) => void;
    select: (item: Item) => void;
    refresh: () => void;
  } = $props();
  let active = $state("");
  let timeline = $state(false);
  let panel = $state<HTMLElement>();
  const current = $derived(
    graph.knopen.find((n) => n.id === (active || initial)) ?? graph.knopen[0],
  );
  const nearby = $derived(connections(graph, current.id));
  const now = $derived(snapshot(graph));
  const newer = $derived(watch && watch.day > graph.peildatum);
  const changes = $derived(graph.knopen.filter((item) => change(item)));
  const action =
    "min-h-10 rounded-lg border border-border px-3 py-2 text-sm font-medium hover:bg-accent disabled:opacity-50";
  function change(item: Item) {
    if (!watch || newer || watch.seen[item.id] === now.seen[item.id]) return "";
    return watch.seen[item.id] ? "Gewijzigd" : "Nieuw";
  }
  async function visit(item: Item) {
    active = item.id;
    timeline = false;
    await tick();
    panel?.focus({ preventScroll: true });
    panel?.scrollIntoView({ block: "start" });
  }
  function subject(item: Item) {
    if (item.soort !== "stemming" && item.soort !== "debat") return "";
    return connections(graph, item.id)
      .map((c) => caption(c.item))
      .join(", ");
  }
</script>

<section class="space-y-4" aria-label="Dossieroverzicht">
  <div class="space-y-1">
    <p
      class="text-xs font-semibold tracking-wider text-muted-foreground uppercase"
    >
      Online onderzoek · Dossier {graph.nummer}
    </p>
    <h3 class="font-serif text-xl leading-snug">{graph.titel}</h3>
    <p class="text-xs text-muted-foreground">
      Overheid.nl en Tweede Kamer · Peildatum {formatAnswerDate(
        graph.peildatum,
      )}
    </p>
  </div>
  <div class="flex flex-wrap gap-2">
    <button class={action} onclick={refresh}>Online vernieuwen</button>
    {#if watch}
      <button class={action} onclick={() => save(watch!.basis)}>
        Niet meer volgen
      </button>
    {:else}
      <button class={action} onclick={() => save(graph.basis, now)}>
        Volg in deze browser
      </button>
    {/if}
  </div>
  {#if watch}
    {#if newer}
      <p>De bewaarde peildatum ligt later. De vergelijking is uitgeschakeld.</p>
    {:else}
      <div class="rounded-lg bg-accent p-3" role="status">
        {changes.length} nieuwe of gewijzigde onderdelen sinds de bewaarde versie
        van {formatAnswerDate(watch.day)}.
        {#if changes.length}
          <button
            class="block py-2 font-semibold underline"
            onclick={() => (timeline = true)}
          >
            Bekijk wijzigingen in tijdlijn
          </button>
          <button
            class={action}
            disabled={graph.meldingen.length > 0}
            onclick={() => save(graph.basis, now)}
          >
            Markeer als bekeken
          </button>
        {/if}
      </div>
    {/if}
  {/if}
  <p class="text-xs leading-relaxed text-muted-foreground">
    Volgen bewaart alleen een vergelijking in deze browser. Vernieuw zelf om
    nieuwe gegevens op te halen. De selectie kan onvolledig zijn. Een
    Kameruitslag bewijst geen inwerkingtreding.
  </p>
  {#each graph.meldingen as note (note)}<p
      class="rounded-lg border border-border p-3"
      role="status"
    >
      {note}
    </p>{/each}
  <div class="flex flex-wrap items-center gap-1 border-b border-border pb-2">
    <button
      class="inline-flex min-h-10 items-center gap-2 rounded-lg px-3 aria-pressed:bg-accent aria-pressed:font-semibold"
      aria-pressed={!timeline}
      onclick={() => (timeline = false)}
    >
      <Network size={16} />Verbanden
    </button>
    <button
      class="inline-flex min-h-10 items-center gap-2 rounded-lg px-3 aria-pressed:bg-accent aria-pressed:font-semibold"
      aria-pressed={timeline}
      onclick={() => (timeline = true)}
    >
      <History size={16} />Tijdlijn
    </button>
    {#if current.id !== graph.basis || timeline}
      <button
        class="ml-auto min-h-10 px-2 underline"
        onclick={() => {
          active = graph.basis;
          timeline = false;
        }}
      >
        Naar basisstuk
      </button>
    {/if}
  </div>
  {#if timeline}
    <p class="text-xs text-muted-foreground">
      Stukken staan op publicatiedatum. Debatten en stemmingen staan op
      vergaderdatum. Wetsverwijzingen hebben geen eigen datum.
    </p>
    <ol class="ml-2 border-l border-border pl-4">
      {#each [...graph.knopen].reverse() as item (item.id)}
        <li
          class="relative pb-3 before:absolute before:top-4 before:-left-[1.3rem] before:size-2 before:rounded-full before:bg-primary"
        >
          <button
            class="w-full rounded-lg border border-border px-3 py-2 text-left hover:bg-accent"
            onclick={() => visit(item)}
          >
            <span class="block text-xs text-muted-foreground">
              {item.datum ? formatAnswerDate(item.datum) : "Zonder datum"} · {caption(
                item,
              )}
              {subject(item) ? "· " + subject(item) : ""}
            </span>
            <strong>{item.titel}</strong>
            {#if change(item)}<span
                class="ml-2 rounded bg-accent px-2 py-1 text-xs"
              >
                {change(item)}
              </span>{/if}
          </button>
        </li>
      {/each}
    </ol>
  {:else}
    <!-- eslint-disable svelte/no-navigation-without-resolve -->
    <section
      class="scroll-mt-20 rounded-xl border border-primary bg-accent p-4"
      bind:this={panel}
      tabindex="-1"
      aria-label="Geselecteerd onderdeel"
    >
      <p class="mb-1 text-xs font-medium">
        {caption(current)}
        {current.datum ? "· " + formatAnswerDate(current.datum) : ""}
        {change(current)}
      </p>
      <h4 class="text-base font-semibold">{current.titel}</h4>
      {#if subject(current)}<p>Betreft {subject(current)}</p>{/if}
      {#if current.detail !== graph.titel}<p class="mt-1">
          {current.detail}
        </p>{/if}
      <div class="mt-3 flex flex-wrap items-center gap-3">
        {#if current.id.startsWith("kst-") && current.datum}
          <button
            class="min-h-10 rounded-lg bg-primary px-3 py-2 font-semibold text-primary-foreground"
            onclick={() => select(current)}
          >
            Analyseer dit stuk
          </button>
        {/if}
        <a
          class="py-2 font-medium underline underline-offset-2"
          href={current.url}
          target="_blank"
          rel="noreferrer"
        >
          Open officiële bron
        </a>
      </div>
    </section>
    <ul class="-mt-4 ml-5 border-l border-border pl-5">
      {#each nearby as link (link.item.id + link.label + link.url)}
        <li
          class="relative pt-3 before:absolute before:top-10 before:-left-5 before:w-5 before:border-t before:border-border"
        >
          <div class="rounded-xl border border-border p-3 hover:border-primary">
            <div class="flex items-center justify-between gap-2 text-xs">
              <span class="font-semibold">
                {link.label} · {caption(link.item)}
              </span>
              <a
                class="shrink-0 underline underline-offset-2"
                href={link.url}
                target="_blank"
                rel="noreferrer"
              >
                Bron verband
              </a>
            </div>
            <button
              type="button"
              class="flex min-h-10 w-full items-center justify-between gap-3 pt-1 text-left hover:underline"
              onclick={() => visit(link.item)}
            >
              <span>{link.item.titel} {change(link.item)}</span><ArrowRight
                class="shrink-0"
                size={16}
              />
            </button>
          </div>
        </li>
      {:else}<li class="pt-4">Geen directe verbanden gevonden.</li>{/each}
    </ul>
    <!-- eslint-enable svelte/no-navigation-without-resolve -->
  {/if}
</section>
