<script lang="ts">
  import { page } from "$app/state";
  import { resolve } from "$app/paths";
  import { tick } from "svelte";
  import {
    ArrowUp,
    ArrowUpRight,
    ArrowRight,
    ArrowLeft,
    Bookmark,
    BookOpen,
    CalendarDays,
    Check,
    ChevronDown,
    ChevronRight,
    CircleHelp,
    History,
    House,
    BriefcaseBusiness,
    Landmark,
    MessageSquare,
    RefreshCw,
    ShieldCheck,
    X,
    Plus,
    Search,
    PanelLeft,
    Compass,
    MessagesSquare,
    Scale,
    Copy,
    Library,
    FileText,
    Menu,
  } from "@lucide/svelte";
  import { examples, laws, sourceUrl, topics } from "./examples";
  import "./designs.css";

  const designs = ["Vraag", "Gids", "Werkbank"];
  const marks = [MessagesSquare, Compass, PanelLeft];
  const icons = [House, BriefcaseBusiness, Landmark];
  const views = ["Vraag stellen", "Geschiedenis", "Bewaard"];
  const navIcons = [MessageSquare, History, Bookmark];
  const mode = $derived(
    designs.findIndex(
      (d) => d.toLowerCase() === page.url.searchParams.get("ui"),
    ) + 1 || 1,
  );
  let view = $state(0),
    active = $state(-1),
    topic = $state(-1),
    second = $state(false);
  let saved = $state<number[]>([]),
    historyList = $state<number[]>([]);
  let draft = $state(""),
    search = $state(""),
    copied = $state(false);
  let modal: HTMLDialogElement,
    panel = $state(""),
    answerTitle: HTMLHeadingElement,
    input: HTMLTextAreaElement;
  let selectedSource = $state(0);
  let current = $derived(active >= 0 ? active : 0);
  let other = $derived((current + 3) % 6);
  let item = $derived(examples[current]);
  let collection = $derived(view === 2 ? saved : historyList);
  let source = $derived(examples[selectedSource]);
  let law = $derived(laws[source.topic]);
  let related = $derived(
    examples
      .map((_, i) => i)
      .filter((i) => topic === -1 || examples[i].topic === topic),
  );
  let results = $derived(
    examples
      .map((_, i) => i)
      .filter((i) =>
        [
          examples[i].title,
          examples[i].question,
          topics[examples[i].topic],
          examples[i].article,
        ]
          .join(" ")
          .toLowerCase()
          .includes(search.trim().toLowerCase()),
      ),
  );

  function close() {
    modal.close();
    panel = "";
    search = "";
  }
  function openPanel(name: string) {
    panel = name;
    if (!modal.open) modal.showModal();
    modal.scrollTop = 0;
    if (name === "Zoeken")
      tick().then(() => modal.querySelector("input")?.focus());
  }
  function reset(n = 0) {
    close();
    view = n;
    topic = -1;
    active = -1;
    selectedSource = 0;
    draft = "";
    copied = false;
    window.scrollTo(0, 0);
  }
  async function choose(index: number) {
    close();
    active = index;
    view = 0;
    selectedSource = index;
    draft = "";
    copied = false;
    historyList = [index, ...historyList.filter((i) => i !== index)];
    window.scrollTo(0, 0);
    await tick();
    answerTitle?.focus({ preventScroll: true });
  }
  function toggleSave() {
    saved = saved.includes(current)
      ? saved.filter((i) => i !== current)
      : [current, ...saved];
  }
  function showSource(index: number) {
    selectedSource = index;
    if (mode !== 3 || !window.matchMedia("(min-width: 1100px)").matches)
      openPanel("Wetsbron");
  }
  function ask() {
    const normalized = draft.toLowerCase().replace(/[?.!]/g, "").trim();
    const exact = related.find((i) =>
      [examples[i].title, examples[i].question].some(
        (q) => q.toLowerCase().replace("?", "") === normalized,
      ),
    );
    if (exact !== undefined) choose(exact);
    else if (!normalized) input?.focus();
    else openPanel("Voorbeeld kiezen");
  }
  async function copyAnswer() {
    try {
      await navigator.clipboard.writeText(
        [
          item.question,
          "Wetvia · Demo · 1 januari 2025",
          item.short,
          item.explanation,
          ...(item.points ?? []),
          item.note,
          sourceUrl(current),
          sourceUrl(other),
        ].join("\n"),
      );
      copied = true;
    } catch {
      openPanel("Kopiëren");
    }
  }
</script>

<svelte:head><title>Wetvia · {designs[mode - 1]} · UI-demo</title></svelte:head>
<div class="wetvia design{mode}">
  {#snippet brand()}
    <button class="brand" onclick={() => reset()} aria-label="Wetvia start">
      <svg
        width="40"
        height="38"
        viewBox="0 0 42 38"
        fill="currentColor"
        aria-hidden="true"
      >
        <path d="M1 7q9 0 18 7v19Q10 26 1 26zM41 7q-9 0-18 7v19q9-7 18-7z" />
        <path d="M10 1q7 1 11 6 4-5 11-6v5q-5 1-11 6-6-5-11-6z" />
        <path
          d="m6 13 3.8 9.8 2.5-4 3.5 6.2M36 13l-3.8 9.8-2.5-4-3.5 6.2"
          stroke="var(--logo)"
          stroke-width="2.1"
          stroke-linecap="round"
          stroke-linejoin="round"
          fill="none"
        />
      </svg>Wetvia</button
    >
  {/snippet}
  {#snippet navigation()}
    <nav aria-label="Hoofdnavigatie">
      {#each views as label, i (label)}
        {@const Icon = navIcons[i]}
        <button class:on={view === i} onclick={() => reset(i)}
          ><Icon size={18} />{i === 0 && mode === 2
            ? "Keuzehulp"
            : label}</button
        >
      {/each}
    </nav>
  {/snippet}
  {#snippet help()}
    <button
      class="help"
      onclick={() => openPanel("Over Wetvia")}
      aria-label="Hulp"><CircleHelp size={19} /><span>Hulp</span></button
    >
  {/snippet}
  {#snippet date()}
    <span class="date"><CalendarDays size={16} />Peildatum 1 januari 2025</span>
  {/snippet}
  {#snippet disclaimer()}
    <p class="notice">
      <ShieldCheck size={17} />Wetvia geeft juridische informatie, geen advies.
      Controleer altijd de bron.
    </p>
  {/snippet}
  {#snippet list(indices: number[])}
    <div class="question-list">
      {#each indices as i (i)}
        <button onclick={() => choose(i)}
          ><span
            ><small>{topics[examples[i].topic]}</small>{examples[i]
              .question}</span
          ><ChevronRight size={19} /></button
        >
      {/each}
    </div>
  {/snippet}
  {#snippet composer()}
    <div class="composer">
      <textarea
        bind:this={input}
        bind:value={draft}
        aria-label="Uw juridische vraag"
        placeholder="Stel hier uw vraag…"
        maxlength="500"
        onkeydown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
            e.preventDefault();
            ask();
          }
        }}></textarea>
      <div class="row">
        <button class="filter" onclick={() => openPanel("Rechtsgebied")}
          ><BookOpen size={17} />{topics[topic] ??
            "Alle rechtsgebieden"}<ChevronDown size={15} /></button
        >
        <button class="send" aria-label="Vraag stellen" onclick={ask}
          ><ArrowUp size={23} /></button
        >
      </div>
    </div>
  {/snippet}
  {#snippet article()}
    <div class="source">
      <div class="row">
        <span class="valid"><Check size={14} /> Geldend op peildatum</span>
      </div>
      <h3>{law.title}</h3>
      <p>Artikel {source.article} {source.part}</p>
      <blockquote>{source.quote}</blockquote>
      {@render date()}
      <!-- eslint-disable svelte/no-navigation-without-resolve -- External JCI URL -->
      <a
        class="external"
        href={sourceUrl(selectedSource)}
        target="_blank"
        rel="noreferrer"
        >Bekijk op wetten.overheid.nl <ArrowUpRight size={16} /></a
      >
      <!-- eslint-enable svelte/no-navigation-without-resolve -->
    </div>
  {/snippet}
  {#snippet answer()}
    <article>
      <div class="row actions">
        {#if mode !== 3}<button
            class="back"
            onclick={() => {
              const t = item.topic;
              reset();
              if (mode === 2) topic = t;
            }}><ArrowLeft size={17} />Terug</button
          >{:else}{@render date()}{/if}
        <div class="tools">
          <button
            title="Kopieer antwoord"
            aria-label="Kopieer antwoord"
            onclick={copyAnswer}
            >{#if copied}<Check size={18} />Gekopieerd{:else}<Copy
                size={18}
              />{/if}</button
          >
          <button aria-pressed={saved.includes(current)} onclick={toggleSave}
            ><Bookmark
              size={18}
              fill={saved.includes(current) ? "currentColor" : "none"}
            />{saved.includes(current) ? "Bewaard" : "Bewaar"}</button
          >
        </div>
      </div>
      <h1 tabindex="-1" bind:this={answerTitle}>{item.question}</h1>
      {#if mode !== 3}{@render date()}{/if}
      <div class="response">
        <div class="eyebrow"><Scale size={18} /> Voorbeeldantwoord</div>
        <h2>
          {item.short}
          <button
            class="ref"
            aria-label="Toon bron 1"
            onclick={() => showSource(current)}>1</button
          >
        </h2>
        <p>{item.explanation}</p>
        {#if item.points}<ul>
            {#each item.points as point (point)}<li>{point}</li>{/each}
          </ul>{/if}
        <p>
          {item.note}
          <button
            class="ref"
            aria-label="Toon bron 2"
            onclick={() => showSource(other)}>2</button
          >
        </p>
      </div>
      <div class="citations">
        {#each [current, other] as id, i (id)}
          <button onclick={() => showSource(id)}
            ><BookOpen size={16} />{i + 1} · Art. {examples[id]
              .article}<ArrowUpRight size={15} /></button
          >{/each}
      </div>
      <button class="related" onclick={() => choose(other)}
        >{examples[other].question}<ArrowRight size={18} /></button
      >
      {@render disclaimer()}
    </article>
  {/snippet}

  {#if mode !== 3}
    <header>
      {@render brand()}{@render navigation()}
      <div class="header-end">
        {@render help()}<button
          class="avatar"
          aria-label="Demoprofiel"
          onclick={() => openPanel("Demoprofiel")}>JD</button
        ><button
          class="mobile"
          aria-label="Menu"
          onclick={() => openPanel("Menu")}><Menu /></button
        >
      </div>
    </header>
  {:else}
    <aside>
      {@render brand()}
      <button class="primary" onclick={() => openPanel("Nieuwe vraag")}
        ><Plus size={18} />Nieuwe vraag</button
      >
      <button onclick={() => openPanel("Zoeken")}
        ><Search size={18} />Zoeken</button
      >
      <button class:on={view === 2} onclick={() => reset(2)}
        ><Bookmark size={18} />Bewaard <span>{saved.length}</span></button
      >
      <h4>Voorbeeldvragen</h4>
      {#each examples as entry, i (entry.title)}
        <button class:on={!view && current === i} onclick={() => choose(i)}
          ><FileText size={16} />{entry.title}</button
        >
      {/each}
      {@render help()}
    </aside>
    <header class="workspace-header">
      <button class="mobile" aria-label="Menu" onclick={() => openPanel("Menu")}
        ><Menu /></button
      >
      <button onclick={() => reset()}><Library size={18} /> Werkbank</button
      ><ChevronRight size={14} /><span
        >{view ? views[view] : topics[item.topic]}</span
      >
      <button class="new" onclick={() => openPanel("Nieuwe vraag")}
        ><Plus size={19} />Nieuwe vraag</button
      >
    </header>
  {/if}

  {#if view}
    <main class="reading">
      <button class="back" onclick={() => reset()}
        ><ArrowLeft size={18} /> Start</button
      >
      <h1>{views[view]}</h1>
      {#if collection.length}{@render list(collection)}
      {:else}<p>
          {view === 2
            ? "U hebt nog geen antwoorden bewaard. Open een antwoord en kies ‘Bewaar’."
            : "Hier komen de voorbeeldvragen die u opent."}
        </p>
        <button class="primary" onclick={() => reset()}
          >Naar de voorbeelden <ArrowRight size={18} /></button
        >{/if}
    </main>
  {:else if mode === 3}
    <main class="workspace">
      {@render answer()}
      <section class="inspector">
        <div class="eyebrow">
          <BookOpen size={17} />Wetsbronnen <span>2</span>
        </div>
        <div class="tabs">
          {#each [current, other] as id, i (id)}<button
              class:on={selectedSource === id}
              onclick={() => showSource(id)}
              >{i + 1} · Art. {examples[id].article}</button
            >{/each}
        </div>
        {@render article()}
      </section>
    </main>
  {:else if active >= 0}
    <main class="reading">{@render answer()}</main>
  {:else if mode === 1}
    <main class="start">
      <section class="hero">
        <div class="canal"></div>
        <h1>Wat wilt u weten?</h1>
        <p>
          Stel uw juridische vraag en krijg heldere uitleg met officiële
          bronnen.
        </p>
        {@render composer()}
      </section>
      <section class="examples">
        <div class="row">
          <h2>Voorbeeldvragen</h2>
          {#if topic === -1}<button onclick={() => (second = !second)}
              ><RefreshCw size={15} /> Andere vragen</button
            >{:else}<button onclick={() => (topic = -1)}
              >Alle vragen <X size={15} /></button
            >{/if}
        </div>
        <div class="cards">
          {#each topic === -1 ? (second ? [3, 4, 5] : [0, 1, 2]) : related as i (i)}
            {@const entry = examples[i]}{@const Icon = icons[entry.topic]}
            <button class="example tone{entry.topic}" onclick={() => choose(i)}>
              <span class="row"
                ><span class="tile"><Icon size={21} /></span><ArrowUpRight
                  size={18}
                /></span
              >
              <span class="label">{topics[entry.topic]}</span>{entry.question}
            </button>
          {/each}
        </div>
        {@render disclaimer()}
      </section>
    </main>
  {:else}
    <main class="guided">
      <div class="steps">
        <span>1</span> Onderwerp <i></i><span class:pending={topic === -1}
          >2</span
        >
        Vraag <i></i><span class="pending">3</span> Uitleg
      </div>
      {#if topic === -1}
        <h1>Waar gaat uw vraag over?</h1>
        <p>Kies een onderwerp. We helpen u stap voor stap verder.</p>
        <div class="topics">
          {#each topics as title, i (title)}
            <button class="tone{i}" onclick={() => (topic = i)}
              ><span class="clay"></span><strong>{title}</strong><span
                class="round"><ArrowRight /></span
              ></button
            >
          {/each}
        </div>
        <button class="direct" onclick={() => openPanel("Nieuwe vraag")}
          ><MessageSquare size={19} /> Zelf een vraag stellen <ArrowUpRight
            size={17}
          /></button
        >
      {:else}
        <div class="choice tone{topic}">
          <span class="clay"></span>
          <h1>{topics[topic]}</h1>
          <p>Welke vraag past bij uw situatie?</p>
          {@render list(related)}
          <button class="back" onclick={() => (topic = -1)}
            ><ArrowLeft size={18} />Ander onderwerp kiezen</button
          >
        </div>
      {/if}
    </main>
  {/if}
  <nav class="switcher" aria-label="Ontwerp kiezen">
    <span>Demo</span>
    {#each designs as design, i (design)}
      {@const Icon = marks[i]}
      <a
        class:on={mode === i + 1}
        aria-current={mode === i + 1 ? "page" : undefined}
        href={resolve(`/ontwerpen?ui=${design.toLowerCase()}`)}
        onclick={() => reset()}><Icon size={16} />{design}</a
      >
    {/each}
  </nav>

  <dialog
    bind:this={modal}
    aria-labelledby="modal-heading"
    onclose={() => {
      panel = "";
      search = "";
    }}
  >
    <div class="row dialog-top">
      <h2 id="modal-heading">{panel}</h2>
      <button aria-label="Sluiten" onclick={close}><X size={20} /></button>
    </div>
    {#if panel === "Menu"}{@render navigation()}{@render help()}{:else if panel === "Wetsbron"}{@render article()}
    {:else if panel === "Over Wetvia"}
      <p>
        Wetvia maakt Nederlandse wetgeving begrijpelijk. Kies een voorbeeldvraag
        en tik op een bronnummer om het wetsartikel te lezen.
      </p>
      <p>
        Dit is een interactieve demo met zes vaste antwoorden op basis van
        wetteksten van 1 januari 2025. Er is geen live AI gekoppeld. Controleer
        de actuele regels op wetten.overheid.nl.
      </p>
    {:else if panel === "Demoprofiel"}
      <p>Jan de Vries · Voorbeeldgebruiker</p>
      <p>
        Uw geschiedenis en bewaarde antwoorden blijven alleen in dit tabblad tot
        u de pagina vernieuwt.
      </p>
      <button class="primary" onclick={() => reset(2)}
        >Bewaard ({saved.length})<ArrowRight size={18} /></button
      >
    {:else if panel === "Rechtsgebied"}
      {#each ["Alle rechtsgebieden", ...topics] as name, i (name)}<button
          class="option"
          onclick={() => {
            topic = i - 1;
            if (mode === 1) close();
            else openPanel("Nieuwe vraag");
          }}
          >{name}{#if topic === i - 1}<Check size={18} />{/if}</button
        >{/each}
    {:else if panel === "Kopiëren"}
      <p>Selecteer en kopieer de tekst hieronder.</p>
      <textarea readonly aria-label="Antwoord"
        >{item.question +
          "\n" +
          item.short +
          "\n" +
          item.explanation +
          "\n" +
          (item.points ?? []).join("\n") +
          "\n" +
          item.note +
          "\n" +
          sourceUrl(current) +
          "\n" +
          sourceUrl(other)}</textarea
      >
    {:else if panel === "Zoeken"}
      <input
        type="search"
        bind:value={search}
        placeholder="Zoek op vraag, onderwerp of artikel"
        aria-label="Zoeken"
      />
      {#if results.length}{@render list(results)}{:else}<p>
          Geen voorbeeld gevonden. Probeer ‘dakkapel’ of ‘bezwaar’.
        </p>{/if}
    {:else if panel === "Nieuwe vraag" || panel === "Voorbeeld kiezen"}
      {#if panel === "Nieuwe vraag"}{@render composer()}{:else}<p>
          Deze demo kan uw vraag niet zelf beantwoorden. Kies een van de
          uitgewerkte voorbeelden.
        </p>{/if}
      {@render list(related)}
    {/if}
  </dialog>
</div>
