<script lang="ts">
  import { resolve } from "$app/paths";
  import { questions } from "./research";
  import BookOpen from "@lucide/svelte/icons/book-open";
  import GraduationCap from "@lucide/svelte/icons/graduation-cap";
  import Landmark from "@lucide/svelte/icons/landmark";
  import CalendarClock from "@lucide/svelte/icons/calendar-clock";
  import Ship from "@lucide/svelte/icons/ship";
  import ArrowUpRight from "@lucide/svelte/icons/arrow-up-right";
  const icons = [BookOpen, GraduationCap, Landmark, CalendarClock, Ship];
  let { all = false } = $props();
</script>

<div class="cards">
  {#each questions.slice(0, all ? 5 : 3) as q, i (q.id)}
    {@const Icon = icons[i]}
    <a href={resolve(`/onderzoek?vraag=${q.id}`)} class="question">
      <div>
        <span class="tile"><Icon size={22} strokeWidth={1.7} /></span
        >{q.category}<ArrowUpRight size={20} />
      </div>
      <h3>{q.title}</h3>
    </a>
  {/each}
</div>
