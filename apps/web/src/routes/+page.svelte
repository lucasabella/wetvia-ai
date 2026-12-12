<script lang="ts">
  import "@fontsource/unifrakturmaguntia/latin-400.css";
  import "@fontsource-variable/eb-garamond/wght.css";
  import "@fontsource-variable/eb-garamond/wght-italic.css";
  import { resolve } from "$app/paths";
  const demo = import.meta.env.VITE_KAMERCHAT_API_BASE === "demo";
  const repo = "https://github.com/lucasabella/wetvia-ai";
</script>

<svelte:head>
  <title>Wetvia — Uit de Tweede Kamer</title>
</svelte:head>

{#snippet ornament()}
  <svg
    class="ornament"
    viewBox="0 0 78 24"
    fill="currentColor"
    aria-hidden="true"
  >
    <path
      d="M1 14Q23 19 56 10Q25 23 1 14M12 16Q18 14 24 11T36 13Q26 12 22 17M28 17Q48 8 39 4Q36 3 35 6Q32 0 40 1Q53 5 28 17M34 16Q63 3 65 9Q67 14 59 13Q67 10 54 11M37 15Q53 9 54 19Q54 24 49 22Q46 20 48 18Q54 21 50 16Q48 13 37 15M20 17Q35 16 40 22Q27 22 20 17M68 10L73 7L77 10L73 13Z"
    />
  </svg>
{/snippet}
<div class="paper">
  <div class="edition">
    <header>
      <div class="masthead">
        <span class="imprint">Nederlandse wetgeving</span>
        <div class="name">{@render ornament()}Wetvia{@render ornament()}</div>
        <span class="imprint">Parlementaire verslagen</span>
      </div>
      <nav aria-label="In deze uitgave">
        <a href="#werkwijze">Werkwijze</a>
        <a href={resolve("/dossier")}>Huurdossier</a>
        <a href={resolve("/bronnen")}>Bronnen</a>
        <a href={resolve("/benchmark")}>Benchmark</a>
      </nav>
    </header>
    <main>
      <section class="lead">
        <div class="intro">
          <h1>Wat zei de<br />Tweede Kamer?</h1>
          <p>
            Vraag Kamerchat wat een Kamerlid over een onderwerp zei. Lees de
            woorden van de spreker terug in het officiële verslag.
          </p>
          <a class="ask" href={resolve("/kamerchat")}
            >Stel een vraag
            <svg
              width="32"
              height="16"
              viewBox="0 0 32 16"
              fill="none"
              stroke="currentColor"
              stroke-width="1.5"
              aria-hidden="true"><path d="M0 8H30M22 1L30 8L22 15" /></svg
            >
          </a>
        </div>
        <img
          src="/gracht.webp"
          width="1774"
          height="887"
          alt=""
          fetchpriority="high"
        />
      </section>
      <section id="werkwijze">
        <h2>Hoe Wetvia werkt</h2>
        <div class="columns">
          <section>
            <h3><span>I.</span> De verslagen</h3>
            <p>
              Wetvia leest de openbare verslagen van de Tweede Kamer. Het
              splitst een debat per spreekbeurt en bewaart de naam, fractie en
              spreektijd bij de tekst.
            </p>
          </section>
          <section>
            <h3><span>II.</span> De zoekvraag</h3>
            <p>
              {#if demo}De demo zoekt op woorden in twee vergaderverslagen.{:else}Kamerchat
                zoekt in de geïndexeerde verslagen.{/if} Met een datum, fractie of
              spreker beperk je de selectie. Probeer eens ‘Wat zei Beckerman over
              de huurverhoging?’
            </p>
          </section>
          <section>
            <h3><span>III.</span> Het bewijs</h3>
            <p>
              Elk citaat heeft een bronnummer. Klik erop voor het fragment met
              de spreker en de datum. Via de bronlink kun je het hele verslag
              raadplegen.
            </p>
          </section>
        </div>
      </section>
      <section class="notes">
        <div>
          <h3>Onder de motorkap</h3>
          <p>
            De webapp is gebouwd met SvelteKit. De volledige versie gebruikt
            FastAPI en PostgreSQL met pgvector om zowel op woorden als op
            betekenis te zoeken. Een taalmodel formuleert het antwoord. {#if demo}De
              demo toont alleen letterlijke fragmenten.{/if}
          </p>
          <a href={resolve("/benchmark")}>Vergelijk de zoekmethoden →</a>
        </div>
        <div>
          <h3>Van debat naar wet</h3>
          <p>
            Wat veranderde er op 1 juli 2024 voor tijdelijke huurcontracten?
            Volg in het huurdossier de weg van het wetsvoorstel naar de nieuwe
            regels en leg de oude en nieuwe wettekst naast elkaar.
          </p>
          <a href={resolve("/dossier")}>Lees het huurdossier →</a>
        </div>
      </section>
    </main>
    <footer>
      <span>Wetvia · Geen juridisch advies</span><a href={repo}
        >Broncode op GitHub</a
      >
    </footer>
  </div>
</div>

<style>
  .paper {
    --ink: #192f27;
    --red: #873820;
    --rule: #817960;
    color-scheme: light;
    min-height: 100dvh;
    color: var(--ink);
    background-color: #f6f1e2;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 180 180' width='180' height='180' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.72' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Cpath fill='%23000' opacity='.10' filter='url(%23n)' d='M0 0h180v180H0z'/%3E%3C/svg%3E");
    font:
      400 20px/1.38 "EB Garamond Variable",
      Georgia,
      serif;
  }
  .edition {
    width: min(1140px, 89%);
    margin: auto;
    padding: 30px 0;
  }
  .masthead,
  nav,
  .name,
  .ask,
  h2,
  footer {
    display: flex;
    align-items: center;
  }
  .masthead,
  footer {
    justify-content: space-between;
  }
  .masthead {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    padding: 5px 0 15px;
  }
  .imprint {
    font-size: 17px;
    font-style: italic;
  }
  .imprint:last-child {
    text-align: right;
  }
  .name {
    font:
      400 82px/1 "UnifrakturMaguntia",
      Georgia,
      serif;
    gap: 25px;
  }
  .ornament {
    width: 72px;
    color: var(--rule);
  }
  .ornament:last-child {
    transform: scaleX(-1);
  }
  nav {
    justify-content: center;
    gap: clamp(25px, 6vw, 90px);
    border-block: 1px solid var(--ink);
    border-top: 4px double var(--ink);
    padding: 11px 0 10px;
    font-size: 15px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    font-weight: 550;
  }
  a:hover {
    color: var(--red);
    text-decoration: underline;
    text-underline-offset: 4px;
  }
  a:focus-visible {
    outline: 2px solid var(--red);
    outline-offset: 5px;
  }
  .lead {
    display: grid;
    align-items: center;
    grid-template-columns: 41% 59%;
    padding: 64px 0 66px;
  }
  .lead img {
    mix-blend-mode: multiply;
    width: 100%;
    filter: sepia(0.26);
  }
  h1 {
    font-size: clamp(50px, 5.55vw, 78px);
    font-weight: 550;
    line-height: 0.96;
    letter-spacing: -0.05em;
  }
  .intro p {
    font-size: clamp(20px, 1.65vw, 24px);
    max-width: 385px;
    margin: 24px 20px 28px 0;
  }
  .ask {
    width: fit-content;
    gap: 28px;
    padding: 12px 24px;
    color: #fffbef;
    background: #183c30;
    font-size: 21px;
    font-weight: 550;
    outline: 1px solid #e8dfc688;
    outline-offset: -5px;
  }
  .ask:hover,
  .ask:focus-visible {
    background: var(--red);
    text-decoration: none;
    color: #fff;
  }
  h2 {
    gap: 20px;
    justify-content: center;
    font-size: 36px;
    font-weight: 550;
    letter-spacing: -0.035em;
    line-height: 1.15;
  }
  h2:before,
  h2:after {
    content: "";
    flex: 1;
    border-top: 4px double var(--ink);
  }
  .columns,
  .notes {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    margin: 34px -32px 48px;
  }
  .columns section,
  .notes div {
    padding: 0 32px;
  }
  .columns section + section,
  .notes div + div {
    border-left: 1px solid var(--rule);
  }
  h3 {
    font-size: 27px;
    font-weight: 600;
    letter-spacing: -0.025em;
    line-height: 1.2;
    margin-bottom: 12px;
  }
  h3 span {
    color: var(--red);
    margin-right: 5px;
    font-weight: 500;
    font-style: italic;
  }
  .notes {
    grid-template-columns: 1fr 1fr;
  }
  .notes:before {
    content: "";
    grid-column: 1/-1;
    border-top: 1px solid var(--rule);
    margin: 0 32px 38px;
  }
  .notes a {
    display: inline-block;
    font-weight: 550;
    color: var(--red);
    margin-top: 15px;
  }
  footer {
    padding-top: 16px;
    border-top: 4px double var(--ink);
    font-size: 16px;
  }
  @media (max-width: 1000px) {
    .name {
      font-size: 70px;
      gap: 12px;
    }
    .ornament {
      width: 44px;
    }
    .imprint {
      font-size: 15px;
    }
    .lead {
      grid-template-columns: 45% 55%;
      padding-block: 46px;
    }
    .columns,
    .notes {
      margin-inline: -18px;
    }
    .columns section,
    .notes div {
      padding-inline: 18px;
    }
    .notes:before {
      margin-inline: 18px;
    }
  }
  @media (max-width: 800px) {
    .imprint {
      display: none;
    }
    .masthead {
      display: flex;
      justify-content: center;
    }
    .lead {
      display: flex;
      flex-direction: column;
      gap: 24px;
      padding: 36px 0 24px;
    }
    .lead img {
      max-width: 560px;
    }
    .intro {
      text-align: center;
    }
    h1 {
      font-size: clamp(42px, 10.8vw, 60px);
    }
    .intro p {
      margin: 18px auto 22px;
      max-width: 420px;
    }
    .ask {
      margin: auto;
    }
    .columns,
    .notes {
      display: block;
      margin: 24px 0;
    }
    .columns section,
    .notes div {
      padding: 0 0 22px;
    }
    .columns section + section,
    .notes div + div {
      border-left: 0;
    }
    .notes {
      border-top: 1px solid var(--rule);
      padding-top: 26px;
      margin-top: 0;
    }
    h2 {
      font-size: 30px;
      gap: 10px;
    }
    .paper {
      font-size: 19px;
    }
    .edition {
      max-width: 590px;
      padding: 16px 0;
    }
    nav {
      gap: 0;
      justify-content: space-between;
      font-size: clamp(12px, 3.8vw, 16px);
      text-transform: none;
      letter-spacing: 0;
    }
    footer {
      font-size: 14px;
      gap: 14px;
      flex-wrap: wrap;
    }
  }
</style>
