<script lang="ts">
  import "./layout.css";
  import type { Snippet } from "svelte";

  let { children }: { children: Snippet } = $props();
</script>

<svelte:head>
  <title>Wetvia</title>
  <link rel="icon" href="/logo.svg" type="image/svg+xml" />
</svelte:head>

{@render children()}
