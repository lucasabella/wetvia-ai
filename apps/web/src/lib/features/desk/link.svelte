<script lang="ts">
  import Arrow from "@lucide/svelte/icons/arrow-up-right";
  let { url, text }: { url: string; text: string } = $props();
</script>

{#if url.startsWith("https://")}
  <!-- eslint-disable-next-line svelte/no-navigation-without-resolve -->
  <a href={url} target="_blank" rel="noopener noreferrer"
    >{text}
    <Arrow
      size={15}
      style="display:inline;vertical-align:middle"
      aria-hidden="true"
    /></a
  >
{/if}
