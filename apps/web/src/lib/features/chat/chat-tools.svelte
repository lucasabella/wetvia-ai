<script lang="ts">
  import { env } from "$env/dynamic/public";
  import { createWetviaClient, type components } from "@wetvia/api-client";
  import ClipboardListIcon from "@lucide/svelte/icons/clipboard-list";
  import FileCheckIcon from "@lucide/svelte/icons/file-check";
  import MapPinIcon from "@lucide/svelte/icons/map-pin";
  import { activities } from "$lib/features/desk/desk";
  import type { ChatStore, ChatTool } from "./chat.svelte";

  type Schema = components["schemas"];
  type Kind = "stappen" | "documenten" | "gemeente";

  let { chat }: { chat: ChatStore } = $props();
  const api = createWetviaClient({
    baseUrl: env.PUBLIC_API_BASE_URL?.trim() || "",
  });

  const routes: Record<Schema["Route"], string> = {
    omgevingsvergunning: "Een omgevingsvergunning aanvragen",
    dakkapel: "Een dakkapel plaatsen",
    initiatiefwetsvoorstel: "Een initiatiefwetsvoorstel indienen",
  };
  const outcomes: Record<Schema["Outcome"], string> = {
    onbekend: "Ik moet de Vergunningcheck nog doen",
    aanvraag: "Vergunning aanvragen",
    melding: "Een melding doen",
    overleg: "Eerst overleggen",
    geen_aanvraag: "Geen aanvraag nodig",
  };
  const titles: Record<Kind, string> = {
    stappen: "Stappenplan",
    documenten: "Documentenlijst",
    gemeente: "Gemeente en loket",
  };

  let dialog = $state<HTMLDialogElement>();
  let kind = $state<Kind>("stappen");
  let route = $state<Schema["Route"]>("dakkapel");
  let outcome = $state<Schema["Outcome"]>("onbekend");
  let activity = $state<Schema["Activity"]>("algemeen");
  let city = $state("");
  let topic = $state("");
  let target = $state<"regels" | "loketten">("regels");
  let local = $state<Schema["LocalDirectory"] | null>(null);
  let services = $state<Schema["ServiceDirectory"] | null>(null);
  let directoryStatus = $state<"idle" | "loading" | "done">("idle");

  const cities = $derived(
    [
      ...new Set([
        ...Object.keys(local?.gemeenten ?? {}),
        ...Object.keys(services?.gemeenten ?? {}),
      ]),
    ].sort((a, b) => a.localeCompare(b, "nl")),
  );
  const directory = $derived(target === "regels" ? local : services);
  const knownCity = $derived(
    directory !== null &&
      Object.keys(directory.gemeenten).some(
        (name) =>
          name.toLocaleLowerCase("nl") === city.trim().toLocaleLowerCase("nl"),
      ),
  );
  const canSearch = $derived(
    directory !== null &&
      topic.trim() !== "" &&
      (target === "loketten" ? city.trim() === "" || knownCity : knownCity),
  );

  const pill =
    "inline-flex min-h-[29px] items-center gap-[7px] rounded-full px-3 text-[13px] font-[650] text-muted-foreground transition-colors hover:bg-foreground/6 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-50";
  const field =
    "mt-1 block min-h-10 w-full rounded-xl bg-card px-3 text-base shadow-[inset_0_0_0_1px_var(--hair)] outline-none focus-visible:shadow-[inset_0_0_0_1.5px_var(--ring)] md:text-sm";
  const label = "block text-sm font-semibold";

  function open(next: Kind): void {
    kind = next;
    dialog?.showModal();
    if (next === "gemeente" && directoryStatus === "idle") {
      void loadDirectories();
    }
  }

  async function loadDirectories(): Promise<void> {
    directoryStatus = "loading";
    const [rules, pages] = await Promise.all([
      api.GET("/api/vergunning/gemeenten").catch(() => null),
      api.GET("/api/loketten/organisaties").catch(() => null),
    ]);
    local = rules?.data ?? null;
    services = pages?.data ?? null;
    directoryStatus = "done";
  }

  async function send(question: string, tool: ChatTool): Promise<void> {
    dialog?.close();
    await chat.submit(question, tool);
  }

  function submit(event: SubmitEvent): void {
    event.preventDefault();
    if (kind === "stappen") {
      const parliament = route === "initiatiefwetsvoorstel";
      void send(
        parliament
          ? `Stappenplan: ${routes[route].toLowerCase()}`
          : `Stappenplan: ${routes[route].toLowerCase()} (Vergunningcheck: ${outcomes[outcome].toLowerCase()})`,
        {
          stappenplan: {
            route,
            uitkomst: parliament ? "onbekend" : outcome,
            afgerond: [],
          },
        },
      );
    } else if (kind === "documenten") {
      void send(
        `Welke gegevens en bijlagen horen bij: ${activities[activity]}?`,
        {
          documenten: {
            activiteit: activity,
            peildatum: chat.peildatum,
            bekeken: [],
          },
        },
      );
    } else if (canSearch && directory) {
      const name = city.trim();
      const term = topic.trim();
      if (target === "regels") {
        void send(`Plaatselijke regels in ${name} over ${term}`, {
          lokale_regels: {
            gemeente: name,
            zoekterm: term,
            peildatum: directory.peildatum,
            aantal: 6,
          },
        });
      } else {
        void send(
          name ? `Loketten in ${name} voor ${term}` : `Loketten voor ${term}`,
          {
            loketten: {
              gemeente: name || null,
              zoekterm: term,
              peildatum: directory.peildatum,
              aantal: 6,
            },
          },
        );
      }
    }
  }
</script>

<button
  type="button"
  class={pill}
  disabled={chat.sending}
  onclick={() => open("stappen")}
>
  <ClipboardListIcon class="size-[15px]" aria-hidden="true" />
  Stappenplan
</button>
<button
  type="button"
  class={pill}
  disabled={chat.sending}
  onclick={() => open("documenten")}
>
  <FileCheckIcon class="size-[15px]" aria-hidden="true" />
  Documentenlijst
</button>
<button
  type="button"
  class={pill}
  disabled={chat.sending}
  onclick={() => open("gemeente")}
>
  <MapPinIcon class="size-[15px]" aria-hidden="true" />
  Gemeente en loket
</button>

<dialog
  bind:this={dialog}
  class="m-auto w-[min(92vw,30rem)] rounded-card bg-card p-0 text-foreground shadow-lift-strong ring-1 ring-hair ring-inset backdrop:bg-[rgb(20_20_24/0.32)] backdrop:backdrop-blur-[2px]"
  aria-labelledby="hulpmiddel-kop"
>
  <form class="space-y-4 p-6" onsubmit={submit}>
    <h2 id="hulpmiddel-kop" class="text-xl font-extrabold tracking-tight">
      {titles[kind]}
    </h2>

    {#if kind === "stappen"}
      <label class={label}>
        Waar wilt u hulp bij?
        <select class={field} bind:value={route}>
          {#each Object.entries(routes) as [id, name] (id)}
            <option value={id}>{name}</option>
          {/each}
        </select>
      </label>
      {#if route !== "initiatiefwetsvoorstel"}
        <label class={label}>
          Wat zegt de Vergunningcheck voor uw activiteit?
          <select class={field} bind:value={outcome}>
            {#each Object.entries(outcomes) as [id, name] (id)}
              <option value={id}>{name}</option>
            {/each}
          </select>
        </label>
      {/if}
      <p class="text-sm text-muted-foreground">
        Wetvia toont de stappen met de officiële bron bij elke stap. Indienen
        doet u zelf bij het officiële loket.
      </p>
    {:else if kind === "documenten"}
      <label class={label}>
        Activiteit uit het Omgevingsloket
        <select class={field} bind:value={activity}>
          {#each Object.entries(activities) as [id, name] (id)}
            <option value={id}>{name}</option>
          {/each}
        </select>
      </label>
      <p class="text-sm text-muted-foreground">
        Kies de activiteit die uit de Vergunningcheck blijkt. Wetvia toont de
        gegevens en bijlagen die de Omgevingsregeling daarvoor vraagt.
      </p>
    {:else}
      <fieldset class="flex gap-1.5">
        <legend class="sr-only">Wat zoekt u?</legend>
        {#each [["regels", "Plaatselijke regels"], ["loketten", "Loketpagina's"]] as [id, name] (id)}
          <label
            class={`cursor-pointer rounded-full px-3 py-1.5 text-[13px] font-[650] has-focus-visible:outline-2 has-focus-visible:outline-ring ${target === id ? "bg-foreground/8 text-foreground" : "text-muted-foreground hover:bg-foreground/4"}`}
          >
            <input
              type="radio"
              class="sr-only"
              name="doel"
              value={id}
              bind:group={target}
            />
            {name}
          </label>
        {/each}
      </fieldset>
      {#if directoryStatus !== "done"}
        <p class="text-sm text-muted-foreground" role="status">
          Gemeenten laden…
        </p>
      {:else if directory === null}
        <p class="text-sm font-semibold text-destructive" role="status">
          {target === "regels"
            ? "Plaatselijke regels zijn op deze server niet geladen."
            : "Loketpagina's zijn op deze server niet geladen."}
        </p>
      {/if}
      <label class={label}>
        Gemeente{target === "loketten" ? " (optioneel)" : ""}
        <input
          class={field}
          list="gemeenten-lijst"
          autocomplete="off"
          bind:value={city}
          aria-invalid={city.trim() !== "" && directory !== null && !knownCity}
        />
      </label>
      <datalist id="gemeenten-lijst">
        {#each cities as name (name)}<option value={name}></option>{/each}
      </datalist>
      {#if city.trim() !== "" && directory !== null && !knownCity}
        <p class="text-sm text-destructive">Kies een gemeente uit de lijst.</p>
      {/if}
      <label class={label}>
        Onderwerp
        <input
          class={field}
          bind:value={topic}
          placeholder="Bijvoorbeeld buurtfeest of kapvergunning"
        />
      </label>
    {/if}

    <div class="flex justify-end gap-2">
      <button
        type="button"
        class="min-h-10 rounded-full px-4 text-sm font-bold text-muted-foreground hover:bg-foreground/5 hover:text-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        onclick={() => dialog?.close()}
      >
        Annuleren
      </button>
      <button
        type="submit"
        class="min-h-10 rounded-full bg-foreground px-4 text-sm font-bold text-background focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:opacity-40"
        disabled={chat.sending || (kind === "gemeente" && !canSearch)}
      >
        Zet in de chat
      </button>
    </div>
  </form>
</dialog>
