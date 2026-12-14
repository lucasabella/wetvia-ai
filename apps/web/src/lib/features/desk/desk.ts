import type { components } from "@wetvia/api-client";
import type { Meta, Match } from "./search";
export type Schema = components["schemas"];
export type Bill = Schema["Voorstel"];
export type Local = {
  rules: Schema["LocalHit"][];
  services: Schema["PublicService"][];
  notes: string[];
  sources: Schema["LocalSource"][];
};
export type Provider = {
  offline: boolean;
  init(): Promise<Meta>;
  guide(
    route: Schema["Route"],
    outcome: Schema["Outcome"],
  ): Promise<Schema["Guidance"]>;
  review(
    activity: Schema["Activity"],
    day: string,
  ): Promise<Schema["DocumentReview"]>;
  local(city: string, topic: string, info: Meta): Promise<Local>;
  search(q: string, info: Meta): Promise<Match>;
  bills(day: string, refresh: boolean): Promise<Bill[]>;
};
const format = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Europe/Amsterdam",
});
export const today = () => format.format(new Date());
export const date = (day: string) =>
  day
    ? new Date(day + "T12:00Z").toLocaleDateString("nl-NL", {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: "Europe/Amsterdam",
      })
    : "";
export const activities: Record<Schema["Activity"], string> = {
  algemeen: "Algemene aanvraaggegevens",
  technische_bouwactiviteit: "Technische bouwactiviteit",
  omgevingsplanactiviteit: "Omgevingsplanactiviteit",
  rijksmonument_wijzigen: "Rijksmonument wijzigen",
  rijksmonument_slopen: "Rijksmonument slopen",
  rijksmonument_verplaatsen: "Rijksmonument verplaatsen",
  rijksmonument_gebruiken: "Rijksmonument gebruiken",
  archeologisch_monument: "Archeologisch monument",
  natura_2000: "Natura 2000",
  grondwater: "Grondwater",
  ontgronding: "Ontgronding",
  ontgronding_rijkswater: "Ontgronding in rijkswater",
  spoorweg: "Spoorweg",
  kabels_spoorweg: "Kabels bij spoorweg",
  bouwwerk_spoorweg: "Bouwwerk bij spoorweg",
  station_spoorweg: "Station bij spoorweg",
  overige_activiteit_spoorweg: "Overige activiteit bij spoorweg",
  lokale_spoorweg: "Lokale spoorweg",
  hoogte_luchthaven: "Hoogte bij luchthaven",
  lozen_vaartuig: "Lozen vanaf vaartuig",
};
const topics: [RegExp, string][] = [
  [/straatfeest|buurtfeest/, "buurtfeest"],
  [/evenement|festival/, "evenement"],
  [/kapvergunning|boom|bomen|kappen/, "boom kappen"],
  [/parkeren|parkeervergunning/, "parkeervergunning"],
  [/paspoort/, "paspoort"],
  [/rijbewijs/, "rijbewijs"],
  [/verhuiz/, "verhuizing"],
  [/terras/, "terras"],
  [/standplaats/, "standplaats"],
  [
    /dakkapel|verbouw|uitbouw|omgevingsvergunning|bouwen/,
    "omgevingsvergunning",
  ],
  [/hond/, "honden"],
  [/geluid/, "geluid"],
  [/afval/, "afval"],
];
export function intent(raw: string, info: Meta) {
  const q = raw.toLowerCase(),
    bounded = " " + q.replace(/[^\p{L}\d'-]+/gu, " ").trim() + " ";
  const city =
    Object.keys(info.municipalities)
      .sort((a, b) => b.length - a.length)
      .find(
        (n) =>
          bounded.includes(" " + n.toLowerCase() + " ") ||
          (n === "'s-Gravenhage" && bounded.includes(" den haag ")) ||
          (n === "'s-Hertogenbosch" && bounded.includes(" den bosch ")),
      ) ?? "";
  const topic = topics.find(([re]) => re.test(q))?.[1];
  const route: Schema["Route"] = q.includes("dakkapel")
    ? "dakkapel"
    : /wetsvoorstel|initiatiefwet|kamerstuk|tweede kamer/.test(q)
      ? "initiatiefwetsvoorstel"
      : "omgevingsvergunning";
  const page = /\b(?:art\.? |artikel |\d+[.:]\d+)/.test(q)
    ? "law"
    : route === "initiatiefwetsvoorstel"
      ? "kamer"
      : /bezwaar|beroep|beslistermijn/.test(q)
        ? "law"
        : topic || /vergunning|omgevingsloket/.test(q)
          ? "permit"
          : "law";
  return { city, topic: topic ?? "omgevingsvergunning", route, page };
}
export function localTerms(topic: string) {
  if (/buurtfeest|straatfeest|evenement|festival/i.test(topic))
    return ["evenement", "buurtfeest", "straatfeest", "festival"];
  if (/boom|bomen|kappen/i.test(topic))
    return [
      "boom",
      "bomen",
      "kappen",
      "kapvergunning",
      "houtopstand",
      "vellen",
    ];
  if (/parkeer/i.test(topic))
    return ["parkeervergunning", "parkeren", "parkeer"];
  return topic
    .toLowerCase()
    .split(/\s+/)
    .filter((t) => t.length >= 3);
}
export function filterBills(
  bills: Bill[],
  term: string,
  only: boolean,
  since: string,
  until: string,
) {
  const terms = term
    .trim()
    .toLowerCase()
    .replace(/\b(\d{2}) (\d{3})\b/g, "$1$2")
    .split(/\s+/);
  return bills.filter(
    (b) =>
      (!only || b.soort.includes("initiatief")) &&
      (!since || b.ontvangen >= since) &&
      (!until || b.ontvangen <= until) &&
      terms.every((t) =>
        [b.documentnummer, b.titel, b.dossiernummer, b.kamerstuk]
          .join(" ")
          .toLowerCase()
          .includes(t),
      ),
  );
}

export function serviceRank(
  topic: string,
  title: string,
  products: string[],
  description: string,
) {
  const terms = localTerms(topic);
  const score = (s: string) =>
    terms.reduce((n, t) => n + Number(s.toLowerCase().includes(t)), 0);
  const base =
    score(title) * 10 + score(products.join(" ")) * 3 + score(description);
  if (!base) return 0;
  const party = /buurtfeest|straatfeest/i.test(topic);
  return (
    base +
    (party && /straatfeest|buurtfeest/i.test(title) ? 35 : 0) +
    (/vergunning|melding/i.test(title) && score(title) ? 15 : 0)
  );
}
