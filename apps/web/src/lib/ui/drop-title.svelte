<script lang="ts">
  let { text }: { text: string } = $props();

  const separator = " ";

  // Words stay whole so a narrow screen wraps between words, not inside one.
  const words = $derived.by(() => {
    let offset = 0;
    return text.split(" ").map((word) => {
      const letters = [...word].map((letter, index) => ({
        letter,
        index: offset + index,
      }));
      offset += word.length + 1;
      return letters;
    });
  });
</script>

<h2 class="drop-title" aria-label={text}>
  {#each words as word, wordIndex (wordIndex)}{wordIndex ? separator : ""}<span
      class="inline-block whitespace-nowrap"
      aria-hidden="true"
      >{#each word as { letter, index } (index)}<span
          class="inline-block"
          style:--letter={index}>{letter}</span
        >{/each}</span
    >{/each}
</h2>

<style>
  .drop-title span span {
    animation: letter-drop 700ms cubic-bezier(0.34, 1.56, 0.64, 1) backwards;
    animation-delay: calc(var(--letter) * 30ms);
  }

  @media (prefers-reduced-motion: reduce) {
    .drop-title span span {
      animation: none;
    }
  }

  @keyframes letter-drop {
    from {
      opacity: 0;
      transform: translateY(-0.4em) rotate(-6deg);
    }
  }
</style>
