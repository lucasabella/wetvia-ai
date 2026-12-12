import cases from "./cases.json";
export { cases };
import publications from "./publications.json";

export const docs = Object.values(publications);
export const excerpts = docs.flatMap((doc) =>
  Object.entries(doc.passages).map(([id, p]) => ({
    id,
    doc,
    ref: p.ref,
    text: p.text,
  })),
);
export type Passage = (typeof excerpts)[number];
export function passage(id: string) {
  const found = excerpts.find((p) => p.id === id);
  if (!found) throw new Error("Onbekende passage: " + id);
  return found;
}

export const questions = [
  {
    id: "regel",
    category: "Wetgeving",
    title: "Mag ik nog een tijdelijk huurcontract krijgen?",
    claims: [
      {
        text: "De Wet vaste huurcontracten trad op 1 juli 2024 in werking. Volgens de nieuwe hoofdregel eindigt de huur niet vanzelf als de afgesproken tijd voorbij is.",
        ids: ["start", "standard"],
      },
      {
        text: "Voor bepaalde groepen kan een contract van maximaal twee jaar wel automatisch eindigen. De verhuurder moet het einde op tijd schriftelijk melden.",
        ids: ["exception", "notice"],
      },
      {
        text: "Is het contract eerder gesloten? Voor de artikelen 249 en 271 blijven dan de oude regels gelden.",
        ids: ["transition"],
      },
    ],
  },
  {
    id: "studenten",
    category: "Uitzonderingen",
    title: "Welke uitzondering geldt voor studenten?",
    claims: [
      {
        text: "De uitzondering geldt voor wie voor de studie tijdelijk in een andere Nederlandse gemeente wil wonen of uit het buitenland komt en in Nederland studeert.",
        ids: ["study"],
      },
      {
        text: "De wettelijke uitzondering betreft contracten van hoogstens twee jaar. De verhuurder moet de einddatum schriftelijk melden, tussen drie maanden en één maand voor afloop.",
        ids: ["exception", "notice"],
      },
    ],
  },
  {
    id: "debat",
    category: "Kamerdebat",
    title: "Waarom wilden de indieners vaste huurcontracten?",
    claims: [
      {
        text: "Nijboer en Grinwis wilden huurders meer zekerheid geven en beschermen tegen ongelijke machtsverhoudingen. Dat staat in hun toelichting bij het voorstel.",
        ids: ["why"],
      },
      {
        text: "Tijdens het debat in de Eerste Kamer op 7 november 2023 pleitte Nijboer voor het vaste contract als norm. Hij benoemde ook het verschil van mening met de BBB.",
        ids: ["speaker"],
      },
      {
        text: "De uiteindelijke wet bevat naast de hoofdregel een uitzondering voor specifieke groepen.",
        ids: ["standard", "exception"],
      },
    ],
  },
  {
    id: "verlenging",
    category: "Verlenging",
    title: "Wat als mijn verhuurder de einddatum niet meldt?",
    claims: [
      {
        text: "Bij de uitzondering voor tijdelijke huur van maximaal twee jaar moet de verhuurder je schriftelijk informeren. Dit mag op zijn vroegst drie maanden en moet uiterlijk één maand voor afloop.",
        ids: ["exception", "notice"],
      },
      {
        text: "Gebeurt dat niet volgens die regel, dan loopt de overeenkomst na afloop voor onbepaalde tijd door.",
        ids: ["notice"],
      },
    ],
  },
  {
    id: "eilanden",
    category: "Tijdelijk werk",
    title: "Kan ik tijdelijk huren voor mijn werk op Texel?",
    claims: [
      {
        text: "Het besluit noemt mensen die voor hun werk tijdelijk woonruimte nodig hebben op Texel, Ameland, Schiermonnikoog, Terschelling of Vlieland.",
        ids: ["islands"],
      },
      {
        text: "De uitzondering in artikel 271 lid 2 geldt voor huur van maximaal twee jaar. Ook hier geldt de schriftelijke informatieplicht.",
        ids: ["exception", "notice"],
      },
    ],
  },
];

const stop = new Set(
  "ik het de dit dat in aan bij van op om voor ook mijn zijn naar welke deze een is als wie met wat waarom hoe kan mag nog uit en er geldt te tot door of worden je moet heb die dan waar was mij over".split(
    " ",
  ),
);
function words(input: string) {
  return (input.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []).filter(
    (t) => t.length > 1 && !stop.has(t),
  );
}
const synonyms: Record<string, string> = {
  studenten: "studie",
  student: "studie",
  studeren: "studie",
  studeer: "studie",
  eiland: "texel",
  waddeneilanden: "texel",
  huurcontracten: "huurovereenkomsten",
  huurcontract: "huurovereenkomst",
  huren: "huur",
  einddatum: "verstrijkt",
  ingangsdatum: "werking",
  ingegaan: "werking",
  ingang: "werking",
  ingaan: "werking",
  ingetreden: "werking",
  verbouwing: "renovatie",
  renoveren: "renovatie",
  verbouwen: "renovatie",
  overlijden: "overleden",
  scheiding: "kinderen",
  gescheiden: "kinderen",
  opvang: "opvangcentrum",
  melding: "schriftelijk",
  melden: "schriftelijk",
  verlengen: "verlenging",
  verlengd: "verlenging",
  verhuizen: "verlaten",
  duurt: "duur",
  tijdelijke: "tijdelijk",
  buitenlandse: "buitenland",
};
export type Mode = "letterlijk" | "uitgebreid";
export function rank(query: string, mode: Mode = "uitgebreid") {
  const tokens = (s: string) =>
    words(s).map((t) => (mode === "uitgebreid" ? (synonyms[t] ?? t) : t));
  const terms = [...new Set(tokens(query))];
  const corpus = excerpts.map((p) => ({
    p,
    words: tokens(p.ref + " " + p.text),
  }));
  const mean =
    corpus.reduce((sum, c) => sum + c.words.length, 0) / corpus.length;
  const weights = terms.map((t) => {
    const n = corpus.filter((c) => c.words.includes(t)).length;
    return Math.log(1 + (corpus.length - n + 0.5) / (n + 0.5));
  });
  // BM25, k1 = 1.2 and b = 0.75
  return corpus
    .map(({ p, words }) => {
      const matched = terms.filter((t) => words.includes(t));
      const score = terms.reduce((s, t, i) => {
        const f = words.filter((w) => w === t).length;
        return (
          s +
          (weights[i] * (2.2 * f)) /
            (f + 1.2 * (0.25 + (0.75 * words.length) / mean))
        );
      }, 0);
      return { p, score, matched, coverage: matched.length / terms.length };
    })
    .filter((r) => r.score > 0 && r.coverage >= 0.4)
    .sort((a, b) => b.score - a.score);
}
