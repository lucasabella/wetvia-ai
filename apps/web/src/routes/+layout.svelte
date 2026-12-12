<script lang="ts">
  import "./layout.css";
  import "./dossier.css";
  import type { Snippet } from "svelte";
  import { resolve } from "$app/paths";
  import { page } from "$app/state";
  import CodeXml from "@lucide/svelte/icons/code-xml";
  import ArrowUpRight from "@lucide/svelte/icons/arrow-up-right";
  import Scale from "@lucide/svelte/icons/scale";
  let { children }: { children: Snippet } = $props();
  const links = [
    ["/", "Verkennen"],
    ["/tijdlijn", "Tijdlijn"],
    ["/bronnen", "Bronnen"],
    ["/benchmark", "Benchmark"],
  ] as const;
  const repo = "https://github.com/lucasabella/wetvia-ai";
</script>

<svelte:head>
  <title>Wetvia · Nederlandse wetgeving verkennen</title>
  <meta
    name="description"
    content="Onderzoek de Wet vaste huurcontracten aan de hand van officiële publicaties, het Kamerdebat en de wijzigingen per 1 juli 2024."
  />
</svelte:head>
<div class="site">
  <a href="#inhoud" class="skip">Naar inhoud</a>
  <header>
    <div class="wrap bar">
      <a class="brand" href={resolve("/")}
        ><img src="/logo.svg" alt="" width="39" height="39" />Wetvia</a
      >
      <nav aria-label="Hoofdnavigatie">
        {#each links as [path, label] (path)}<a
            href={resolve(path)}
            aria-current={page.route.id === path ||
            (page.route.id === "/onderzoek" && path === "/")
              ? "page"
              : undefined}>{label}</a
          >{/each}
      </nav>
      <a class="repo" href={repo} target="_blank" rel="noreferrer"
        ><CodeXml size={17} />GitHub <ArrowUpRight size={14} /></a
      >
    </div>
  </header>
  <main id="inhoud" class="wrap">{@render children()}</main>
  <footer>
    <div class="wrap bar">
      <span><Scale size={17} /> Historisch dossier · Geen juridisch advies</span
      ><a href={repo}>Luca Sabella <ArrowUpRight size={14} /></a>
    </div>
  </footer>
</div>
