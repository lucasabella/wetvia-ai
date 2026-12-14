import { serviceRank, type Provider, type Schema, localTerms } from "./desk";
import { refreshBills } from "./kamer";
import { engine, type Law, type Model, type Meta } from "./search";
function bytes(id: string) {
  const value = document.getElementById("data-" + id)?.textContent;
  if (!value) throw Error("Ontbrekend bestand");
  const raw = atob(value),
    data = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) data[i] = raw.charCodeAt(i);
  return data;
}
async function read<T>(id: string, raw = bytes(id)): Promise<T> {
  const stream = new Blob([raw])
    .stream()
    .pipeThrough(new DecompressionStream("gzip"));
  return new Response(stream).json();
}
async function prepare(info: Meta) {
  const data = bytes("laws");
  const [hash, model, rows] = await Promise.all([
    crypto.subtle.digest("SHA-256", data),
    read<Model>("semantic"),
    read<Law[]>("laws", data),
  ]);
  if (
    Array.from(new Uint8Array(hash), (n) =>
      n.toString(16).padStart(2, "0"),
    ).join("") !== model.digest ||
    rows.length !== info.lawCount
  )
    throw Error("Index");
  return engine(info, rows, model);
}
let ready: ReturnType<typeof prepare> | undefined;
type Source = {
  bron: Schema["LocalSource"];
  artikelen: Omit<Schema["LocalHit"], "bron">[];
};
export const offline: Provider = {
  offline: true,
  init: () => read("index"),
  async guide(route, outcome) {
    return (await read<Record<string, Schema["Guidance"]>>("routes"))[
      route + "/" + outcome
    ];
  },
  review: (activity) => read("docs-" + activity),
  async search(q, info) {
    ready ??= prepare(info);
    return (await ready)(q);
  },
  bills: (day, live) => (live ? refreshBills(day) : read("bills")),
  async local(city, topic, info) {
    const code = city ? info.municipalities[city] : "overig";
    const source = city ? await read<Source[]>(code) : [];
    const available = document.getElementById("data-services-" + code);
    const services = available
      ? await read<Schema["PublicService"][]>("services-" + code)
      : [];
    const words = localTerms(topic);
    const score = (s: string) =>
      words.reduce((sum, w) => sum + Number(s.toLowerCase().includes(w)), 0);
    function top<T>(items: T[], value: (item: T) => number) {
      return items
        .map((x) => ({ x, n: value(x) }))
        .filter((a) => a.n > 0)
        .sort((a, b) => b.n - a.n)
        .slice(0, 6)
        .map((a) => a.x);
    }
    const rules = source.flatMap((s) =>
      s.artikelen.map((a) => ({ ...a, bron: s.bron })),
    );
    return {
      rules: top(
        rules,
        (r) =>
          score(r.kop) * 8 +
          score(r.tekst) +
          Number(
            /vergunning|melding|verbod/i.test(r.kop) && score(r.tekst) > 0,
          ) *
            4,
      ),
      services: top(services, (s) =>
        serviceRank(topic, s.titel, s.productnamen, s.omschrijving),
      ),
      notes: available
        ? []
        : [
            "Deze gemeente heeft geen loketpagina’s in de selectie. Controleer de website van de gemeente.",
          ],
      sources: source.map((s) => s.bron),
    };
  },
};
