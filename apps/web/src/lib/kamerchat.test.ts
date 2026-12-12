import { describe, expect, it } from "vitest";
import { extracts, speakers } from "$kamer/api/demo";
import type { Filters } from "$kamer/types";

function ask(content: string, filters: Filters = {}) {
  return extracts({ messages: [{ role: "user", content }], filters });
}

describe("Kamerchat sample", () => {
  it.each([
    "Wat zei Beckerman over de huurverhoging?",
    "Wie sprak over dakloosheid?",
    "Wat zei Ergin over onlinedata?",
  ])("returns traceable verbatim quotes for %s", (question) => {
    const { bronnen, citaten, punten } = ask(question);
    expect(bronnen.length).toBeGreaterThan(0);
    expect(citaten).toHaveLength(bronnen.length);
    bronnen.forEach(({ chunk_id, tekst, metadata }, index) => {
      expect(citaten[index]).toEqual({ bron_id: chunk_id, quote: tekst });
      expect(punten[index].bron_ids).toEqual([chunk_id]);
      expect(punten[index].tekst).toContain(tekst);
      expect(metadata.bron_url).toContain(chunk_id.slice(0, 36));
    });
  });
  it("applies speaker, party and inclusive date filters", () => {
    const date = "2023-12-19";
    expect(speakers("becker").sprekers).toEqual([
      { naam: "Beckerman", fractie: "SP", aantal: 2 },
    ]);
    const term = "huurverhoging";
    expect(
      ask(term, { van: date, tot: date, fractie: "sp", spreker: "beckerman" })
        .bronnen,
    ).toHaveLength(1);
    for (const filters of [
      { van: "2024-01-01" },
      { tot: "2023-12-18" },
      { fractie: "VVD" },
      { spreker: "Ergin" },
    ]) {
      expect(ask(term, filters).bronnen).toEqual([]);
    }
  });
  it("avoids attributing a passage to an unrelated speaker", () => {
    expect(ask("Wat zei Ergin over de huurverhoging?").status).toBe("onzeker");
    expect(ask("Wat zei de Kamer over dakkapellen?").citaten).toEqual([]);
  });
});
