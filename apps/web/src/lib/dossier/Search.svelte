<script lang="ts">
  import { resolve } from "$app/paths";
  import Search from "@lucide/svelte/icons/search";
  import ArrowRight from "@lucide/svelte/icons/arrow-right";
  import { goto } from "$app/navigation";
  import { questions } from "./research";
  let { initial = "" } = $props();

  let input: HTMLInputElement;
  function submit(e: SubmitEvent) {
    e.preventDefault();
    const q = input.value.trim();
    if (!q) {
      input.focus();
      return;
    }
    const match = questions.find(
      (item) => item.title.toLowerCase() === q.toLowerCase(),
    );
    void goto(
      resolve(
        `/onderzoek?${match ? "vraag=" + match.id : "q=" + encodeURIComponent(q)}`,
      ),
    );
  }
</script>

<form
  role="search"
  class="search"
  onsubmit={submit}
  action={resolve("/onderzoek")}
  method="get"
>
  <Search size={20} strokeWidth={1.7} />
  <input
    bind:this={input}
    name="q"
    value={initial}
    placeholder="Zoek in dit dossier"
    aria-label="Zoek in het dossier"
    required
    maxlength="200"
    pattern=".*\S.*"
  />
  <button class="primary" aria-label="Zoeken"><ArrowRight size={21} /></button>
</form>
