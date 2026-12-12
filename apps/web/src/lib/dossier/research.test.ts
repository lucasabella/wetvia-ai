import { createHash } from "node:crypto";
import { measure } from "./experiment";
import snapshot from "./cosine.json";
import { describe, it, expect } from "vitest";
import { questions, rank, passage, excerpts, cases } from "./research";
describe("dossier 36 195", () => {
  it("resolves every evidence reference uniquely", () => {
    expect(new Set(excerpts.map((p) => p.id)).size).toBe(excerpts.length);
    for (const id of [
      ...questions.flatMap((q) => q.claims.flatMap((c) => c.ids)),
      ...cases.map((c) => c[1]).filter(Boolean),
    ])
      expect(passage(id).doc.url).toMatch(
        /^https:\/\/(zoek.officielebekendmakingen.nl|www.eerstekamer.nl)\//,
      );
  });
  it("keeps literal and normalized rankings distinct", () => {
    expect(rank("studenten", "letterlijk")).toHaveLength(0);
    expect(rank("studenten")[0].p.id).toBe("study");
    expect(rank("werk op Texel")[0].p.id).toBe("islands");
  });
  it("does not fill gaps with unrelated text", () => {
    for (const q of [
      "",
      "???",
      "de het",
      "huur en belasting op aandelen",
      "Hoe hoog is mijn huurtoeslag?",
    ])
      expect(rank(q)).toHaveLength(0);
  });
  it("replays the development set", () => {
    const report = measure("uitgebreid");
    expect(report.abstained).toBe(4);
    expect(report.recall).toBeGreaterThanOrEqual(0.7);
    expect(report.recall).toBeGreaterThan(measure("letterlijk").recall);
  });
});

it("replays one cosine score for every query and passage", () => {
  const texts = Object.fromEntries(
    excerpts.map((p) => [p.id, p.ref + " " + p.text]),
  );
  expect(
    createHash("sha256")
      .update(JSON.stringify([texts, cases]))
      .digest("hex"),
  ).toBe(snapshot.sha256);
  expect(snapshot.ids).toEqual(excerpts.map((p) => p.id));
  expect(Object.keys(snapshot.scores)).toEqual(cases.map(([q]) => q));
  for (const values of Object.values(snapshot.scores)) {
    expect(values.length).toBe(excerpts.length);
    expect(values.every((n) => n >= -1 && n <= 1)).toBe(true);
  }
  expect(measure("vector", 1).recall).toBe(0);
  expect(measure("hybride", 1).recall).toBe(measure("uitgebreid").recall);
  expect(measure("vector", 0).abstained).toBeLessThan(
    measure("vector", 1).abstained,
  );
});

it("reproduces the published top-three and abstention counts at 0.40", () => {
  const methods = ["letterlijk", "uitgebreid", "vector", "hybride"] as const;
  expect(
    methods.map((mode) => {
      const result = measure(mode);
      return [
        result.rows.filter((r) => r.expected && r.ok).length,
        result.abstained,
      ];
    }),
  ).toEqual([
    [10, 4],
    [14, 4],
    [6, 2],
    [14, 2],
  ]);
});
