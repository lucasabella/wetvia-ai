import { mount } from "svelte";
import { offline } from "./offline";
import Workspace from "./workspace.svelte";
mount(Workspace, {
  target: document.getElementById("app")!,
  props: { provider: offline },
});
