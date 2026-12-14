<script lang="ts">
  import { activities, date, type Provider, type Schema } from "./desk";
  import Link from "./link.svelte";
  let {
    provider,
    route,
    day,
  }: { provider: Provider; route: Schema["Route"]; day: string } = $props();
  let outcome = $state<Schema["Outcome"]>("onbekend");
  let activity = $state<Schema["Activity"]>("algemeen");
  let reviewed = $state<string[]>([]);
  let done = $state<string[]>([]);
  const plan = $derived(provider.guide(route, outcome));
  const review = $derived(
    outcome === "aanvraag" ? provider.review(activity, day) : null,
  );
  const parliament = $derived(route === "initiatiefwetsvoorstel");
  function download(lines: string[]) {
    const file = new Blob(["\ufeff" + lines.join("\r\n")], {
      type: "text/plain;charset=utf-8",
    });
    const url = URL.createObjectURL(file);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "Wetvia-" + route + "-" + day + ".txt";
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function savePlan(guide: Schema["Guidance"]) {
    download([
      "Wetvia · " + route + " · " + guide.gecontroleerd_op,
      guide.aandachtspunt,
      guide.loket ?? "",
      ...guide.stappen.flatMap((s) => [
        "",
        (done.includes(s.id) ? "[x] " : "[ ] ") + s.actie,
        s.citaat,
        s.bron,
      ]),
    ]);
  }
  function saveReview(result: Schema["DocumentReview"]) {
    download([
      "Wetvia · " + activities[activity] + " · " + day,
      result.toelichting,
      ...result.selectie.meldingen,
      "Nog te controleren bij het loket. Afvinken bevestigt geen volledigheid.",
      ...result.punten.flatMap((p) => [
        "",
        (reviewed.includes(p.id) ? "[x] " : "[ ] ") + p.actie,
        "Artikel " + p.artikel,
        p.citaat,
        result.selectie.bronnen.find((b) => b.chunk_id === p.bron_id)?.metadata
          .bron_url ?? "",
      ]),
    ]);
  }
</script>

<section class="box">
  <div class="row">
    <h2>
      {parliament
        ? "Zelf een voorstel indienen"
        : route === "dakkapel"
          ? "Een dakkapel plaatsen"
          : "Omgevingsvergunning"}
    </h2>
    <button class="sub" onclick={() => window.print()}
      >Print of bewaar als pdf</button
    >
  </div>
  {#if !parliament}
    <label
      >Wat zegt de Vergunningcheck voor jouw activiteit?
      <select
        bind:value={outcome}
        onchange={() => {
          reviewed = [];
          done = [];
        }}
      >
        <option value="onbekend">Ik moet de check nog doen</option>
        <option value="aanvraag">Vergunning aanvragen</option>
        <option value="melding">Een melding doen</option>
        <option value="overleg">Eerst overleggen</option>
        <option value="geen_aanvraag">Geen aanvraag nodig</option>
      </select></label
    >
  {/if}
  {#await plan}
    <p>Stappen ophalen…</p>
  {:then guide}
    <p class="notice">{guide.aandachtspunt}</p>
    {#if guide.loket}<Link
        url={guide.loket}
        text="Open het officiële loket"
      />{/if}
    <div class="row">
      <strong>{done.length} van {guide.stappen.length} stappen afgerond</strong
      ><progress value={done.length} max={guide.stappen.length}></progress>
    </div>
    {#each guide.stappen as step, index (step.id)}
      <div class="step">
        <label class="check"
          ><input
            type="checkbox"
            value={step.id}
            disabled={step.id === "check" && outcome === "onbekend"}
            bind:group={done}
          /><span><b>{index + 1}. {step.document ?? ""}</b> {step.actie}</span
          ></label
        >
        <details>
          <summary>Bron en citaat</summary>
          <blockquote>{step.citaat}</blockquote>
          <Link url={step.bron} text="Bekijk de bron" />
        </details>
      </div>
    {/each}
    <button onclick={() => savePlan(guide)}>Bewaar stappen als tekst</button>
    <p>
      <small
        >Stappen gecontroleerd op {date(guide.gecontroleerd_op)}. Je voortgang
        geldt tot je de route verlaat of de uitkomst wijzigt.</small
      >
    </p>
  {:catch}<p role="alert">
      Stappen niet beschikbaar. Probeer het opnieuw.
    </p>{/await}
</section>
{#if review}
  <section class="box">
    <h2>Gegevens en bijlagen</h2>
    <p>
      Kies de activiteit uit het Omgevingsloket. Bekijk elke activiteit
      afzonderlijk. Houd je persoonlijke gegevens bij jezelf.
    </p>
    <label
      >Activiteit<select bind:value={activity} onchange={() => (reviewed = [])}>
        {#each Object.entries(activities) as [id, name] (id)}<option value={id}
            >{name}</option
          >{/each}
      </select></label
    >
    {#await review}
      <p>Bronnen controleren…</p>
    {:then result}
      <p class="notice">{result.toelichting}</p>
      {#each result.selectie.meldingen as note, i (i)}<p>{note}</p>{/each}
      {#if result.selectie.ontbrekende_artikelen.length}<p role="alert">
          Ontbrekende artikelen: {result.selectie.ontbrekende_artikelen.join(
            ", ",
          )}
        </p>{/if}
      <div class="row">
        <strong
          >{reviewed.length} van {result.punten.length} punten bekeken</strong
        ><button class="sub" onclick={() => (reviewed = [])}
          >Opnieuw beginnen</button
        >
      </div>
      {#each result.punten as point (point.id)}
        {@const source = result.selectie.bronnen.find(
          (b) => b.chunk_id === point.bron_id,
        )}
        <div class="step">
          <label class="check"
            ><input
              type="checkbox"
              value={point.id}
              bind:group={reviewed}
            /><span>{point.actie}</span></label
          >
          <details>
            <summary>Artikel {point.artikel} · lees het citaat</summary>
            <blockquote>{point.citaat}</blockquote>
            {#if source}<Link
                url={source.metadata.bron_url}
                text={source.metadata.regeling_titel}
              />{/if}
          </details>
        </div>
      {/each}
      <button onclick={() => saveReview(result)}
        >Bewaar documentenlijst als tekst</button
      >
      <h3>Alle geselecteerde artikelen</h3>
      {#each result.selectie.bronnen as source (source.chunk_id)}
        <details>
          <summary
            >{source.metadata.regeling_titel} · artikel {source.metadata
              .artikel}
            {source.metadata.opschrift ?? ""}</summary
          >
          <blockquote>{source.tekst}</blockquote>
          <Link url={source.metadata.bron_url} text="Open wetten.overheid.nl" />
        </details>
      {/each}
    {:catch}<p role="alert">
        Documentenlijst niet beschikbaar voor deze datum. Controleer het
        Omgevingsloket.
      </p>{/await}
  </section>
{/if}
