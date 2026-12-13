<script lang="ts">
  import Workspace from "$lib/features/desk/workspace.svelte";
  import { server } from "$lib/features/desk/server";
  import { resolve } from "$app/paths";
</script>

<Workspace provider={server} home={resolve("/")} />
