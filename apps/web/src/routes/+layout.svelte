<script lang="ts">
  import "./layout.css";
  import "./dossier.css";
  import type { Snippet } from "svelte";
  import { resolve } from "$app/paths";
  import { page } from "$app/state";

  import ArrowUpRight from "@lucide/svelte/icons/arrow-up-right";

  let { children }: { children: Snippet } = $props();
  const links = [
    ["/dossier", "Dossier"],
    ["/kamerchat", "Kamerchat"],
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
    content="Onderzoek de Wet vaste huurcontracten en doorzoek Kamerdebatten met verwijzingen naar officiële publicaties."
  />
</svelte:head>
{#if page.route.id === "/" || page.route.id === "/kamerchat"}{@render children()}{:else}
  <div class="site">
    <a href="#inhoud" class="skip">Naar inhoud</a>
    <header>
      <div class="wrap bar">
        <a class="brand" href={resolve("/")}
          ><img src="/logo.svg" alt="" width="26" height="30" />Wetvia</a
        >
        <nav aria-label="Hoofdnavigatie">
          {#each links as [path, label] (path)}<a
              href={resolve(path)}
              aria-current={page.route.id === path ||
              (page.route.id === "/onderzoek" && path === "/dossier")
                ? "page"
                : undefined}>{label}</a
            >{/each}
        </nav>
      </div>
    </header>
    <main id="inhoud" class="wrap">{@render children()}</main>
    <footer>
      <div class="wrap bar">
        <span>Dossier 36 195 · Geen juridisch advies</span>
        <a href={repo} target="_blank" rel="noreferrer"
          >GitHub <ArrowUpRight size={14} /></a
        >
      </div>
    </footer>
  </div>
{/if}
