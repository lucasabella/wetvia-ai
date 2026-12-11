import type { components } from "@wetvia/api-client";

export type Graph = components["schemas"]["Dossier"];
export type Item = components["schemas"]["DossierNode"];
export type Watch = {
  basis: string;
  day: string;
  seen: Record<string, string>;
};
const key = "wetvia.dossiers.v1";

export function watchList(): Watch[] {
  try {
    const data = JSON.parse(localStorage.getItem(key) ?? "[]");
    if (!Array.isArray(data)) return [];
    return data.filter(
      (w) =>
        typeof w?.basis === "string" &&
        /^kst-\d{5}-\d{1,4}$/.test(w.basis) &&
        typeof w.day === "string" &&
        w.seen &&
        typeof w.seen === "object",
    );
  } catch {
    return [];
  }
}

// Keep only public ids and fingerprints locally. No prompts, quotes or generated text.
export function snapshot(graph: Graph): Watch {
  const seen: Record<string, string> = {};
  for (const node of graph.knopen) {
    const edges = graph.relaties.filter(
      (e) => e.naar === node.id || e.van === node.id,
    );
    const value = JSON.stringify([node, edges]);
    let hash = 0;
    for (let i = 0; i < value.length; i++)
      hash = (Math.imul(31, hash) + value.charCodeAt(i)) | 0;
    seen[node.id] = String(hash);
  }
  return { basis: graph.basis, day: graph.peildatum, seen };
}

export function saveWatch(basis: string, next?: Watch) {
  const rest = watchList().filter((w) => w.basis !== basis);
  const updated = next ? [next, ...rest] : rest;
  localStorage.setItem(key, JSON.stringify(updated));
  return updated;
}

const reverse: Record<string, string> = {
  vervangt: "vervangen door",
  "besproken tijdens": "debat over",
  "uitslag Tweede Kamer": "stemming over",
  "verwijst naar": "genoemd in",
};

export function connections(graph: Graph, id: string) {
  const nodes = new Map(graph.knopen.map((n) => [n.id, n]));
  return graph.relaties
    .flatMap((edge) => {
      if (edge.van !== id && edge.naar !== id) return [];
      const outgoing = edge.van === id;
      const item = nodes.get(outgoing ? edge.naar : edge.van);
      const label = outgoing
        ? edge.verband
        : (reverse[edge.verband] ?? edge.verband);
      return item ? [{ item, label, url: edge.bron }] : [];
    })
    .sort(
      (a, b) =>
        Number(a.label === "zelfde dossier") -
          Number(b.label === "zelfde dossier") ||
        a.item.id.localeCompare(b.item.id, "nl", { numeric: true }),
    );
}

export function caption(item: Item) {
  if (item.id.startsWith("kst-")) return "Stuk " + item.id.split("-")[2];
  if (item.soort === "wet") return "Wetsverwijzing";
  if (item.soort === "debat") return "Debat";
  return item.soort === "stemming" ? "Stemming" : item.soort;
}
