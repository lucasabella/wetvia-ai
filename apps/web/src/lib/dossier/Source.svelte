<script lang="ts">
  import type { Passage } from "./research";
  import ExternalLink from "@lucide/svelte/icons/external-link";
  let { item }: { item: Passage } = $props();
</script>

<article class="panel source">
  <span class="label">{item.doc.label}</span>
  <h3>{item.doc.title}</h3>
  <p class="meta">{item.ref} · {item.doc.date}</p>
  <blockquote>{item.text}</blockquote>

  <!-- eslint-disable svelte/no-navigation-without-resolve -- External publication URL -->
  <a
    href={item.doc.url +
      "#:~:text=" +
      encodeURIComponent(
        item.text.split(" ").slice(0, 12).join(" "),
      ).replaceAll("-", "%2D")}
    target="_blank"
    rel="noreferrer"
    class="link">Open officiële bron <ExternalLink size={15} /></a
  >
</article>
<!-- eslint-enable svelte/no-navigation-without-resolve -->
