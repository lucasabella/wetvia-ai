<script lang="ts">
  import { resolve } from "$app/paths";
  import { questions } from "./research";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  let { exclude = "" } = $props();
</script>

<ul class="questions">
  {#each questions.filter((q) => q.id !== exclude) as q (q.id)}
    <li>
      <a href={resolve(`/onderzoek?vraag=${q.id}`)} class="question"
        >{q.title}<ArrowRight size={17} strokeWidth={1.6} /></a
      >
    </li>
  {/each}
</ul>
