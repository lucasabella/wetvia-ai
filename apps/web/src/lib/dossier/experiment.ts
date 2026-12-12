import snapshot from "./cosine.json";
import { rank, passage, cases, type Mode } from "./research";
export type Experiment = Mode | "vector" | "hybride";
const scores: Record<string, number[]> = snapshot.scores;

// Replay on fixed queries only: never substitute the closest cached question.
function replay(q: string, mode: Experiment, threshold: number) {
  const lexical = rank(q, mode === "letterlijk" ? mode : "uitgebreid");
  if (mode === "uitgebreid" || mode === "letterlijk") return lexical;
  const semantic = scores[q]
    .map((score, i) => ({ p: passage(snapshot.ids[i]), score }))
    .filter((h) => h.score >= threshold)
    .sort((a, b) => b.score - a.score);
  if (mode === "vector") return semantic;
  const fused = new Map<string, number>();
  for (const list of [lexical, semantic]) {
    list.forEach(({ p }, i) =>
      fused.set(p.id, (fused.get(p.id) ?? 0) + 1 / (60 + i + 1)),
    );
  }
  return Array.from(fused, ([id, score]) => ({ p: passage(id), score })).sort(
    (a, b) => b.score - a.score,
  );
}
export function measure(mode: Experiment, threshold = 0.4) {
  const rows = cases.map(([q, expected]) => {
    const hits = replay(q, mode, threshold);
    const position = hits.findIndex((h) => h.p.id === expected) + 1;
    return {
      q,
      expected,
      position,
      hits,
      ok: expected ? position > 0 && position <= 3 : !hits.length,
    };
  });
  const positives = rows.filter((r) => r.expected);
  const negatives = rows.filter((r) => !r.expected);
  return {
    rows,
    recall: positives.filter((r) => r.ok).length / positives.length,
    mrr:
      positives.reduce((sum, r) => sum + (r.position ? 1 / r.position : 0), 0) /
      positives.length,
    abstained: negatives.filter((r) => r.ok).length,
    total: negatives.length,
  };
}
