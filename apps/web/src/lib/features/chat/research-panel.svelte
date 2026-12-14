<script lang="ts">
  import { env } from "$env/dynamic/public";
  import { createWetviaClient, type components } from "@wetvia/api-client";
  import Landmark from "@lucide/svelte/icons/landmark";
  import { onDestroy, tick, type Snippet } from "svelte";
  import { formatAnswerDate, type ChatStore } from "./chat.svelte";

  import DossierPanel from "./dossier-panel.svelte";
  import {
    saveWatch,
    watchList,
    type Graph,
    type Watch,
    type Item,
  } from "./dossier";

  let graph = $state<Graph | null>(null);
  let initial = $state("");
  let watches = $state<Watch[]>([]);
  let { chat, children }: { chat: ChatStore; children?: Snippet } = $props();
  const api = createWetviaClient({
    baseUrl: env.PUBLIC_API_BASE_URL?.trim() || "",
  });
  type Schema = components["schemas"];
  let dialog: HTMLDialogElement;
  let answer = $state<HTMLElement>();
  let terms = $state("");
  let billsOnly = $state(true);
  let papers = $state<Schema["PaperLink"][] | null>(null);
  let selected = $state<Schema["PaperLink"] | null>(null);
  let task = $state<Schema["Task"]>("uitleg");
  let question = $state("");
  let cloud = $state(false);
  let result = $state<Schema["ResearchResult"] | null>(null);
  let busy = $state("");
  let error = $state("");
  let catalog = $state<Schema["ModelList"] | null>(null);
  let showModels = $state(false);
  let pending: AbortController | null = null;
  const last = $derived(chat.turns.at(-1));
  const uncertain = $derived(
    last?.answer?.status === "onzeker" && last.result === undefined,
  );
  const field =
    "mt-1 block w-full rounded-lg border border-border bg-background px-3 py-2 text-base";
  const primary =
    "min-h-10 rounded-lg bg-primary px-4 py-2 font-semibold text-primary-foreground disabled:opacity-50";
  const secondary =
    "min-h-10 rounded-lg px-3 text-sm font-medium hover:bg-accent disabled:opacity-50";

  function download(report: Schema["ResearchResult"]) {
    const lines = [
      "Wetvia · Online onderzoek · " + formatAnswerDate(report.peildatum),
      ...report.meldingen,
      "",
      ...report.punten.flatMap((point) => [
        point.tekst,
        ...point.bewijs.map((ref) =>
          ref.label.startsWith("D")
            ? "[" + ref.label + "] Dossiergegevens · " + ref.citaat
            : "[" + ref.label + "] “" + ref.citaat + "”",
        ),
        "",
      ]),
      ...(report.concept
        ? ["CONCEPT · Juridische controle nodig", report.concept, ""]
        : []),
      "Geraadpleegde bronnen",
      ...report.bronnen.map(
        (s) =>
          "[" +
          s.label +
          "] " +
          s.soort +
          " · " +
          formatAnswerDate(s.datum) +
          " · " +
          s.titel +
          "\n" +
          s.url,
      ),
    ];
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8" }),
    );
    link.download =
      "Wetvia-" + selected?.identifier + "-" + report.peildatum + ".txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  function cancel() {
    pending?.abort();
    pending = null;
    busy = "";
    cloud = false;
  }
  onDestroy(cancel);

  function save(basis: string, next?: Watch) {
    try {
      watches = saveWatch(basis, next);
      error = "";
    } catch {
      error = "Opslaan in deze browser is niet gelukt.";
    }
  }

  function choose(node: Item) {
    if (!node.datum || !graph) return;
    selected = {
      identifier: node.id,
      titel: graph.titel,
      soort: node.titel,
      datum: node.datum,
      url: node.url,
    };
    graph = null;
    result = null;
    cloud = false;
    task = "dossier";
    if (question === "Wat zou dit voorstel veranderen en voor wie?")
      question = "Welke stukken en gebeurtenissen hangen samen met dit stuk?";
    error = "";
    dialog.scrollTop = 0;
  }

  async function loadGraph(identifier: string) {
    if (pending) return;
    const controller = new AbortController();
    pending = controller;
    initial = identifier;
    busy = "Dossier online ophalen bij Overheid.nl en de Tweede Kamer…";
    error = "";
    cloud = false;
    try {
      const { data, response } = await api.POST("/api/kamer/dossier", {
        body: { identifier, peildatum: chat.peildatum, internet: true },
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      if (!data) {
        error =
          response.status === 503
            ? "Online onderzoek is uitgeschakeld."
            : response.status === 404
              ? "Dit stuk ontbreekt op de peildatum."
              : "Online ophalen van het dossier is mislukt.";
        return;
      }
      graph = data;
      await tick();
      dialog.scrollTop = 0;
    } catch {
      if (!controller.signal.aborted)
        error = "Online ophalen van het dossier is mislukt.";
    } finally {
      if (pending === controller) {
        pending = null;
        busy = "";
      }
    }
  }

  function open(models: boolean) {
    showModels = models;
    graph = null;
    watches = watchList();
    error = "";
    catalog = null;
    if (!models) {
      question =
        chat.draft.trim() ||
        (uncertain ? last?.question : "") ||
        "Wat zou dit voorstel veranderen en voor wie?";
      terms = question.match(/\b\d{2} ?\d{3}\b/)?.[0] ?? "";
      papers = null;
      selected = null;
      result = null;
      billsOnly = true;
      task = "uitleg";
    }
    dialog.showModal();
    if (models) void run("models");
  }

  async function run(action: "models" | "search" | "analyse") {
    if (pending) return;
    const controller = new AbortController();
    pending = controller;
    const { signal } = controller;
    const mode = chat.activeMode;
    error = "";
    busy =
      action === "models"
        ? "Modellen ophalen…"
        : action === "search"
          ? "Online zoeken op Overheid.nl…"
          : "Online bronnen ophalen en controleren…";
    try {
      if (action === "models") {
        catalog = null;
        const { data } = await api.GET("/api/models/{mode}", {
          params: { path: { mode } },
          signal,
        });
        if (!data) throw new Error();
        if (!signal.aborted) catalog = data;
      } else if (action === "search") {
        papers = null;
        const { data, response } = await api.POST("/api/kamer/zoeken", {
          body: {
            internet: true,
            zoekterm: terms.trim(),
            alleen_voorstellen: billsOnly,
            peildatum: chat.peildatum,
          },
          signal,
        });
        if (signal.aborted) return;
        if (!data) {
          error =
            response.status === 503
              ? "Online onderzoek is uitgeschakeld."
              : response.status === 422
                ? "Gebruik alleen woorden, spaties, cijfers en streepjes."
                : "Online zoeken is mislukt. Probeer het opnieuw.";
          return;
        }
        papers = data;
      } else if (selected) {
        result = null;
        const { data } = await api.POST("/api/kamer/analyse", {
          body: {
            internet: true,
            mode,
            peildatum: chat.peildatum,
            identifier: selected.identifier,
            vraag: question.trim(),
            taak: task,
            cloud_toestemming: mode === "cloud" && cloud,
          },
          signal,
        });
        if (!data) throw new Error();
        if (signal.aborted) return;
        result = data;
        await tick();
        answer?.focus();
      }
    } catch {
      if (!signal.aborted)
        error =
          action === "models"
            ? "Modellenlijst niet bereikbaar. Controleer de ingestelde aanbieder."
            : "Online onderzoek is mislukt. Controleer de publicatie of probeer het opnieuw.";
    } finally {
      if (pending === controller) {
        pending = null;
        busy = "";
        cloud = false;
      }
    }
  }
</script>

<div
  class="mx-auto flex w-full max-w-[774px] flex-wrap items-center gap-1 px-1.5 pt-2.5 md:px-2.5"
>
  {@render children?.()}
  <button
    type="button"
    class="inline-flex min-h-[29px] items-center gap-[7px] rounded-full px-3 text-[13px] font-[650] text-muted-foreground transition-colors hover:bg-foreground/6 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-50"
    disabled={chat.sending}
    onclick={() => open(false)}
  >
    <Landmark size={15} aria-hidden="true" />
    {uncertain
      ? "Online verder zoeken in Kamerstukken"
      : "Kamerstukken onderzoeken"}
  </button>
  <button
    type="button"
    class="inline-flex min-h-[29px] items-center gap-[7px] rounded-full px-3 text-[13px] font-[650] text-muted-foreground transition-colors hover:bg-foreground/6 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-50"
    disabled={chat.activeModeAvailable !== true}
    onclick={() => open(true)}
  >
    Controleer {chat.activeMode === "local" ? "lokale" : "cloud"} modellen
  </button>
</div>

<!-- External publication links are supplied by the official-source adapters. -->
<!-- eslint-disable svelte/no-navigation-without-resolve -->
<dialog
  bind:this={dialog}
  onclose={cancel}
  aria-labelledby="research-title"
  class="m-auto max-h-[92dvh] w-[min(94vw,44rem)] overflow-y-auto rounded-card bg-card text-foreground shadow-lift-strong ring-1 ring-hair ring-inset backdrop:bg-[rgb(20_20_24/0.32)] backdrop:backdrop-blur-[2px]"
>
  <header
    class="sticky top-0 z-10 flex items-center justify-between border-b border-hair bg-card px-5 py-3"
  >
    <h2 id="research-title" class="text-lg font-semibold">
      {showModels ? "Beschikbare modellen" : "Tweede Kamer"}
    </h2>
    <button class={secondary} onclick={() => dialog.close()}>Sluiten</button>
  </header>
  <div class="space-y-4 p-5 text-sm leading-relaxed">
    {#if showModels}
      {#if catalog}
        <p>Ingesteld model · <strong>{catalog.configured}</strong></p>
        {#if !catalog.models.includes(catalog.configured) && !(chat.activeMode === "local" && catalog.models.includes(catalog.configured + ":latest"))}
          <p role="status">
            Het ingestelde model ontbreekt in de lijst. Controleer de modelnaam
            in de serverconfiguratie.
          </p>
        {/if}
        <ul
          class="max-h-64 divide-y divide-border overflow-y-auto rounded-lg border border-border"
        >
          {#each catalog.models as name (name)}
            <li class="p-2 font-mono break-all">{name}</li>
          {:else}<li class="p-3">Geen modellen gevonden.</li>{/each}
        </ul>
      {/if}
      <button class={secondary} disabled={!!busy} onclick={() => run("models")}>
        Opnieuw ophalen
      </button>
    {:else if graph}
      {@const view = graph}
      <button
        class={secondary}
        disabled={!!busy}
        onclick={() => {
          graph = null;
          error = "";
        }}
      >
        ← Terug naar {selected ? "Kamerstuk" : "zoeken"}
      </button>
      {#if busy}<p role="status">{busy}</p>{/if}
      <fieldset disabled={!!busy} class="min-w-0">
        {#key view}
          <DossierPanel
            graph={view}
            {initial}
            watch={watches.find((w) => w.basis === view.basis)}
            {save}
            select={choose}
            refresh={() => loadGraph(initial)}
          />
        {/key}
      </fieldset>
    {:else if !selected}
      {#if watches.length}
        <h3 class="font-semibold">Gevolgde dossiers</h3>
        <p>
          Vernieuwen deelt alleen openbare nummers met Overheid.nl en de Tweede
          Kamer.
        </p>
        {#each watches as watch (watch.basis)}
          <div class="flex flex-wrap items-center justify-between gap-1">
            <button
              type="button"
              class={secondary}
              disabled={!!busy}
              onclick={() => loadGraph(watch.basis)}
            >
              Dossier {watch.basis.split("-")[1]} online vernieuwen
            </button>
            <button
              type="button"
              class={secondary}
              disabled={!!busy}
              onclick={() => save(watch.basis)}
            >
              Verwijder uit lijst
            </button>
          </div>
        {/each}
      {/if}
      <p>
        Zoek online naar een voorstel, toelichting of ander Kamerstuk tot en met {formatAnswerDate(
          chat.peildatum,
        )}. Alleen de openbare zoekterm gaat naar Overheid.nl. Vul geen
        persoonsgegevens of vertrouwelijke informatie in.
      </p>
      <form
        class="space-y-3"
        onsubmit={(event) => {
          event.preventDefault();
          void run("search");
        }}
      >
        <label class="block font-medium">
          Dossiernummer of woorden uit de titel
          <input
            class={field}
            placeholder="Bijvoorbeeld 36 571 of volmachtstemmen"
            bind:value={terms}
            disabled={!!busy}
            oninput={() => (papers = null)}
            minlength="2"
            maxlength="80"
            required
          />
        </label>
        <label class="flex items-center gap-2">
          <input
            type="checkbox"
            bind:checked={billsOnly}
            disabled={!!busy}
            onchange={() => (papers = null)}
          />Alleen wetsvoorstellen
        </label>
        <button class={primary} disabled={!!busy || terms.trim().length < 2}>
          Zoek online
        </button>
      </form>
      {#if papers}
        <p role="status" class="font-medium">
          Online gezocht · {papers.length
            ? papers.length + " resultaten"
            : "Geen resultaten. Probeer minder woorden of een dossiernummer."}
        </p>
        {#each papers as paper (paper.identifier)}
          <button
            type="button"
            class="block w-full space-y-1 rounded-xl border border-border p-3 text-left hover:bg-accent"
            onclick={() => {
              selected = paper;
              error = "";
            }}
          >
            <span class="block text-xs text-muted-foreground">
              {paper.identifier} · {formatAnswerDate(paper.datum)}
            </span>
            <strong class="block">{paper.soort}</strong>
            <span class="block">{paper.titel}</span>
          </button>
        {/each}
      {/if}
    {:else}
      <button
        class={secondary}
        disabled={!!busy}
        onclick={() => {
          selected = null;
          result = null;
          error = "";
          cloud = false;
        }}
      >
        ← Terug naar resultaten
      </button>
      <p class="rounded-xl bg-accent p-3">
        <strong class="block">
          {selected.soort} · {formatAnswerDate(selected.datum)}
        </strong>
        <a
          class="underline underline-offset-2"
          href={selected.url}
          target="_blank"
          rel="noreferrer"
        >
          {selected.identifier} · {selected.titel}
        </a>
      </p>
      <p>
        Een wetsvoorstel is geen bewijs van geldend recht. Wetvia haalt het
        gekozen stuk en waar beschikbaar de bijbehorende stukken 2 en 3 online
        op.
      </p>
      <div class="space-y-2 border-y border-border py-3">
        <button
          type="button"
          class="min-h-10 rounded-lg border border-border px-3 font-semibold hover:bg-accent"
          disabled={!!busy}
          onclick={() => selected && loadGraph(selected.identifier)}
        >
          Bekijk verbanden en tijdlijn
        </button>
        <p class="text-xs text-muted-foreground">
          Haalt openbare dossiergegevens op bij Overheid.nl en de Tweede Kamer.
          Hiervoor is geen taalmodel nodig.
        </p>
      </div>
      <form
        class="space-y-3"
        onsubmit={(event) => {
          event.preventDefault();
          void run("analyse");
        }}
      >
        <label class="block font-medium">
          Opdracht
          <select
            class={field}
            bind:value={task}
            disabled={!!busy}
            onchange={() => (result = null)}
          >
            <option value="dossier">Onderzoek verbanden en stemmingen</option>
            <option value="uitleg">Leg het Kamerstuk uit</option>
            <option value="vergelijk">Vergelijk met geldend recht</option>
            <option value="beslisnota">Schrijf een conceptbeslisnota</option>
            <option value="wetsvoorstel">Schets een wetsvoorstel</option>
            <option value="toelichting">
              Schets een memorie van toelichting
            </option>
          </select>
        </label>
        <label class="block font-medium">
          Vraag of instructie
          <textarea
            class={field}
            bind:value={question}
            oninput={() => (result = null)}
            disabled={!!busy}
            maxlength="2000"
            rows="3"
            required></textarea>
        </label>
        {#if task === "dossier"}
          <p>
            De analyse haalt ook openbare dossiergegevens bij de Tweede Kamer
            op. Het model ontvangt de geselecteerde dossiergegevens en
            bronfragmenten.
          </p>
        {/if}
        {#if chat.activeMode === "cloud"}
          <label class="flex items-start gap-2">
            <input
              type="checkbox"
              class="mt-1"
              bind:checked={cloud}
              disabled={!!busy}
            />Ik geef toestemming om deze vraag en bronfragmenten door {chat.cloudProcessor ??
              "de EU-cloudaanbieder"} te laten verwerken.
          </label>
        {:else}
          <p>
            Het lokale model verwerkt de vraag. De bronhouders ontvangen alleen
            openbare nummers.
          </p>
        {/if}
        <button
          class={primary}
          disabled={!!busy ||
            !question.trim() ||
            chat.activeModeAvailable !== true ||
            (chat.activeMode === "cloud" && !cloud)}
        >
          Analyseer met online bronnen
        </button>
      </form>
      {#if result}
        <section
          class="space-y-4 border-t border-border pt-4"
          bind:this={answer}
          tabindex="-1"
          aria-label="Resultaat van online onderzoek"
        >
          <h3 class="text-base font-semibold">
            Online onderzoek · {formatAnswerDate(result.peildatum)}
          </h3>
          {#each result.meldingen as note (note)}<p
              class="text-muted-foreground"
            >
              {note}
            </p>{/each}
          {#each result.punten as point, i (i)}
            <div class="space-y-2">
              <p class="text-base">{point.tekst}</p>
              {#each point.bewijs as ref, j (j)}
                {@const source = result.bronnen.find(
                  (s) => s.label === ref.label,
                )}
                {#if source}
                  <blockquote class="border-l-2 border-primary pl-3">
                    <a
                      class="font-semibold underline underline-offset-2"
                      href={source.url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      {source.label} · {source.soort}
                    </a>
                    <p class="mt-1 font-serif">{ref.citaat}</p>
                  </blockquote>
                {/if}
              {/each}
            </div>
          {/each}
          {#if result.concept}
            <h3 class="font-semibold">Concept · juridische controle nodig</h3>
            <p class="whitespace-pre-wrap">{result.concept}</p>
          {/if}
          {#if result.punten.length}
            {@const report = result}
            <button
              type="button"
              class={primary}
              onclick={() => download(report)}
            >
              Download met bronverwijzingen
            </button>
          {/if}
          <h3 class="font-semibold">Geraadpleegde bronnen</h3>
          {#each result.bronnen as source (source.label)}
            <details class="rounded-lg border border-border p-3">
              <summary class="cursor-pointer font-medium">
                {source.label} · {source.soort} · {formatAnswerDate(
                  source.datum,
                )}
              </summary>
              <a
                class="my-2 block underline"
                href={source.url}
                target="_blank"
                rel="noreferrer"
              >
                {source.titel}
              </a>
              {#each source.passages as passage, i (i)}<p
                  class="mt-2 font-serif"
                >
                  {passage}
                </p>{/each}
            </details>
          {/each}
        </section>
      {/if}
    {/if}
    {#if busy && !graph}<p role="status">{busy}</p>{/if}
    {#if error}<p role="alert">{error}</p>{/if}
  </div>
</dialog>
<!-- eslint-enable svelte/no-navigation-without-resolve -->
