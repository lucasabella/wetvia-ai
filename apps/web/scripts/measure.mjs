import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { engine } from "../src/lib/features/desk/search.ts";
const [dir, file] = process.argv.slice(2);
const read = (name) =>
  JSON.parse(gunzipSync(readFileSync(dir + "/" + name + ".gz")));
const search = engine(read("index"), read("laws"), read("semantic"));
const cases = readFileSync(file, "utf8")
  .split("\n")
  .filter((l) => l.startsWith("{"))
  .map((l) => JSON.parse(l))
  .filter((c) => c.gouden_bronnen.length);
for (const hybrid of [false, true]) {
  const ranks = cases.map(
    (c) =>
      search(c.vraag, hybrid).rows.findIndex((r) =>
        c.gouden_bronnen.some(
          (b) =>
            r[0] === b.bwb_id &&
            r[1] === b.artikel &&
            (!b.onderdeel || b.onderdeel === r[6]),
        ),
      ) + 1,
  );
  console.log({
    hybrid,
    n: ranks.length,
    hit1: ranks.filter((x) => x === 1).length,
    hit8: ranks.filter(Boolean).length,
    mrr: ranks.reduce((a, x) => (x ? a + 1 / x : a), 0) / ranks.length,
  });
}
