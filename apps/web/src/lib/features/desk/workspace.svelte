<script lang="ts">
  import { onMount } from "svelte";
  import Search from "@lucide/svelte/icons/search";
  import BookOpen from "@lucide/svelte/icons/book-open";
  import Landmark from "@lucide/svelte/icons/landmark";
  import ClipboardList from "@lucide/svelte/icons/clipboard-list";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  import Guide from "./guide.svelte";
  import Bills from "./bills.svelte";
  import Link from "./link.svelte";
  import { intent, date, type Provider, type Schema, type Local } from "./desk";
  import { explain, type Meta, type Match } from "./search";
  import "./workspace.css";
  let { provider, home }: { provider: Provider; home?: string } = $props();
  const tabs = [
    ["home", "Vraag stellen"],
    ["permit", "Vergunning & loket"],
    ["kamer", "Tweede Kamer"],
    ["law", "Wetgeving"],
  ];
  const examples = [
    [
      ClipboardList,
      "Wonen",
      "Welke documenten heb ik nodig voor een dakkapel?",
    ],
    [Landmark, "Tweede Kamer", "Hoe dien ik een initiatiefwetsvoorstel in?"],
    [BookOpen, "Bezwaar", "Hoeveel tijd heb ik om bezwaar te maken?"],
    [
      ClipboardList,
      "Gemeente",
      "Ik wil een buurtfeest in Utrecht organiseren.",
    ],
  ] as const;
  let info = $state.raw<Meta>(),
    failed = $state(false);
  let page = $state("home"),
    query = $state(""),
    asked = $state(""),
    city = $state(""),
    topic = $state("omgevingsvergunning");
  let route = $state<Schema["Route"]>("omgevingsvergunning"),
    local = $state.raw<Promise<Local>>(),
    result = $state.raw<Promise<Match>>();
  let register = $state(false),
    billTerm = $state(""),
    environment = $state(true);
  onMount(() => {
    provider
      .init()
      .then((x) => (info = x))
      .catch(() => (failed = true));
  });
  function navigate(id: string) {
    page = id;
    local = undefined;
    result = undefined;
    route = "omgevingsvergunning";
    environment = true;
    asked = "";
    query = "";
    topic = "omgevingsvergunning";
    city = "";
    register = id === "kamer";
    billTerm = "";
    window.scrollTo(0, 0);
  }
  function findLocal() {
    if (info && topic.trim().length >= 2)
      local = provider.local(city, topic.trim(), info);
  }
  function ask(value: string, forceLaw = false) {
    if (!info || !value.trim()) return;
    query = value.trim();
    const target = intent(query, info);
    page = forceLaw ? "law" : target.page;
    asked = query;
    route = target.route;
    city = target.city;
    topic = target.topic;
    environment =
      topic === "omgevingsvergunning" ||
      /kapvergunning|boom|kappen|bouwen/.test(query.toLowerCase());
    local = undefined;
    result = undefined;
    if (page === "permit" && city) findLocal();
    if (page === "law" || (page === "permit" && route === "dakkapel"))
      result = provider.search(query, info);
    register =
      !/hoe .*dien|hoe .*indien|zelf|opstellen|schrijf|procedure/i.test(query);
    billTerm =
      query.match(/\b\d{2} ?\d{3}\b/)?.[0] ??
      query.match(/\bover (.+?)[?.!]*$/i)?.[1] ??
      "";
  }
</script>

<div class="wetvia">
  <header>
    <div class="wrap bar">
      <button class="brand" onclick={() => navigate("home")}
        ><span>§</span>Wetvia</button
      >
      <nav aria-label="Onderdelen">
        {#each tabs as [id, title] (id)}
          <button
            disabled={!info}
            aria-current={page === id ? "page" : undefined}
            onclick={() => navigate(id)}>{title}</button
          >
        {/each}
      </nav>
      {#if home}
        <!-- eslint-disable-next-line svelte/no-navigation-without-resolve -->
        <a href={home}>Naar de chat</a>
      {:else}<small class="badge">Laptopeditie</small>{/if}
    </div>
  </header>
  <main class="wrap">
    {#if failed}<p role="alert">
        Gegevens niet beschikbaar. Open het volledige bestand in een recente
        browser of controleer de API-verbinding.
      </p>
    {:else if !info}<p>Bronnen laden…</p>
    {:else}
      {#if page === "home"}
        <div class="intro">
          <span class="eyebrow">Nederlandse wet- en regelgeving</span>
          <h1>Waar wil je hulp bij?</h1>
          <p>
            Vind een officiële bron, bereid een aanvraag voor of volg
            wetsvoorstellen.
          </p>
        </div>
      {:else}
        <div class="row">
          <h1>{tabs.find((t) => t[0] === page)?.[1]}</h1>
          <small>Peildatum {date(info.day)}</small>
        </div>
      {/if}
      <form
        class="question"
        onsubmit={(e) => {
          e.preventDefault();
          ask(query, page === "law");
        }}
      >
        <Search aria-hidden="true" size={23} /><input
          aria-label="Vraag of zoekterm"
          maxlength="400"
          required
          bind:value={query}
          placeholder={page === "law"
            ? "Bijv. artikel 6:7 Awb of proeftijd"
            : "Stel je vraag in gewone taal…"}
        />
        <button class="primary" type="submit" disabled={!query.trim()}
          >Zoek <ArrowRight size={18} /></button
        >
      </form>
      {#if page === "home"}
        <div class="hint">
          {provider.offline
            ? "Je vraag blijft op je laptop. Alleen externe links en het actualiseren van de Kamerlijst gebruiken internet."
            : "Je vraag wordt door de Wetvia-server verwerkt."}
        </div>
        <div class="examples">
          {#each examples as [Icon, label, text] (label)}
            <button onclick={() => ask(text)}
              ><span><Icon size={20} />{label}</span>{text}<ArrowRight
                size={18}
              /></button
            >
          {/each}
        </div>
        {#if provider.offline}
          <section class="counts" aria-label="Beschikbare gegevens">
            {#each [[Object.keys(info.titles).length, "landelijke regelingen"], [Object.keys(info.municipalities).length, "gemeenten"], [info.services, "loketpagina’s"], [info.billCount, "Kamerregistraties"]] as [n, label] (label)}
              <div><b>{Number(n).toLocaleString("nl-NL")}</b>{label}</div>
            {/each}
          </section>
        {/if}
      {:else}
        {#if asked}<div class="row">
            <strong>{asked}</strong>{#if page !== "law"}<button
                class="sub"
                onclick={() => ask(asked, true)}>Zoek ook in wetgeving</button
              >{/if}
          </div>{/if}
        {#if page === "kamer"}
          <div class="row">
            <button class:primary={!register} onclick={() => (register = false)}
              >Indienen als Kamerlid</button
            >
            <button class:primary={register} onclick={() => (register = true)}
              >Voorstellen bekijken</button
            >
          </div>
          <div hidden={register}>
            <Guide {provider} route="initiatiefwetsvoorstel" day={info.day} />
          </div>
          <div hidden={!register}>
            {#key asked}<Bills
                {provider}
                day={info.day}
                initial={billTerm}
              />{/key}
          </div>
        {:else if page === "permit"}
          <section class="box">
            <h2>Vind je loket en lokale regels</h2>
            <form
              class="filters"
              onsubmit={(e) => {
                e.preventDefault();
                findLocal();
              }}
            >
              <label
                >Gemeente<select
                  bind:value={city}
                  onchange={() => (local = undefined)}
                  ><option value="">Andere overheden</option>
                  {#each Object.keys(info.municipalities).sort() as name (name)}<option
                      value={name}>{name}</option
                    >{/each}
                </select></label
              >
              <label
                >Onderwerp<input
                  bind:value={topic}
                  oninput={() => (local = undefined)}
                  required
                  minlength="2"
                  maxlength="80"
                /></label
              >
              <button type="submit">Zoek lokaal</button>
            </form>
            {#if !city}<p>
                Kies je gemeente voor lokale regels en loketten. Zonder gemeente
                zoek je bij andere overheden.
              </p>{/if}
            {#if local}
              {#await local}<p>Lokale bronnen doorzoeken…</p>
              {:then data}
                <h3>{city || "Andere overheden"} · {topic}</h3>
                {#each data.notes as n, i (i)}<p class="notice">{n}</p>{/each}
                {#each data.services as item, i (i)}
                  <div class="service">
                    <Link url={item.url} text={item.titel} /><small
                      >{item.organisatie}</small
                    >
                  </div>
                {:else}<p>
                    Geen passend loket in deze selectie. Controleer de officiële
                    website.
                  </p>{/each}
                {#if city}
                  <h3>Lokale bepalingen</h3>
                  {#each data.rules as rule, i (i)}<details>
                      <summary>{rule.kop} · {rule.bron.titel}</summary>
                      <blockquote>{rule.tekst}</blockquote>
                      <Link url={rule.bron.url} text="Lees de regeling" />
                    </details>
                  {:else}<p>
                      Geen teksttreffer. Hieruit volgt geen vrijstelling.
                    </p>{/each}
                  <details>
                    <summary
                      >Alle {data.sources.length} geselecteerde regelingen in {city}</summary
                    >
                    {#each data.sources as src (src.identifier)}<p>
                        <Link url={src.url} text={src.titel} />
                      </p>{/each}
                  </details>
                {/if}
              {:catch}<p role="alert">
                  Lokale bronnen konden niet worden gelezen.
                </p>{/await}
            {/if}
          </section>
          {#if environment}
            <label
              >Soort hulp<select
                bind:value={route}
                onchange={() => (result = undefined)}
                ><option value="omgevingsvergunning">Omgevingsvergunning</option
                ><option value="dakkapel">Dakkapel</option></select
              ></label
            >
            {#key route + asked}<Guide
                {provider}
                {route}
                day={info.day}
              />{/key}
          {:else}
            <p class="notice">
              Controleer bij het loket welke melding, vergunning of bijlagen
              nodig zijn. De lokale selectie bevat niet alle regels voor een
              adres.
            </p>
            <button onclick={() => (environment = true)}
              >Ook een omgevingsvergunning voorbereiden</button
            >
          {/if}
        {/if}
        {#if result}
          <section class="box" aria-live="polite">
            {#await result}<p>Landelijke bronnen doorzoeken…</p>
            {:then match}
              {#if match.answer}<h2>In het kort</h2>
                <p class="notice">{match.answer}</p>{/if}
              {#if match.rows.length}
                <h2>{match.exact ? "Gevonden bepaling" : "Bronpassages"}</h2>
                <p>
                  {match.rows.length} fragmenten. Controleer de context en uitzonderingen
                  in de volledige regeling.
                </p>
                {#each match.rows as law, i (i)}
                  {@const explanation =
                    provider.offline && info ? explain(law, info) : null}
                  <details open={i === 0}>
                    <summary
                      >{info.titles[law[0]] ?? law[0]} · artikel {law[1]}
                      {law[5] ? "lid " + law[5] : ""}
                      {law[6] ? "onderdeel " + law[6] : ""}
                      {law[2]}</summary
                    >
                    {#if explanation && explanation !== match.answer}<p>
                        {explanation}
                      </p>{/if}
                    <blockquote>{law[3]}</blockquote>
                    <Link
                      url={law[4]}
                      text="Controleer op wetten.overheid.nl"
                    />
                  </details>
                {/each}
              {:else}<h2>Onvoldoende onderbouwing</h2>
                <p>
                  Ik vind geen passende bepaling in de selectie. Geef de wet én
                  het artikel, of probeer een ander trefwoord.
                </p>
                <Link
                  url="https://wetten.overheid.nl/"
                  text="Zoek in alle landelijke wetten"
                />{/if}
            {:catch}<p role="alert">
                Zoeken mislukt. Controleer of je de volledige versie gebruikt.
              </p>{/await}
          </section>
        {:else if page === "law"}<div class="row">
            {#each ["Artikel 6:7 Awb", "Artikel 7:634 BW", "Artikel 9.21 RvOTK", "Artikel 7.3 Omgevingsregeling"] as q (q)}<button
                onclick={() => ask(q, true)}>{q}</button
              >{/each}
          </div>{/if}
      {/if}
      <footer>
        Peildatum {date(info.day)} · Selectie van officiële bronnen. Controleer de
        actuele tekst bij de bron. Wetvia geeft algemene informatie, geen persoonlijk
        juridisch advies.
      </footer>
    {/if}
  </main>
</div>
