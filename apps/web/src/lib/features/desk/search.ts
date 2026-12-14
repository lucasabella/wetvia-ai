export type Law = [
  string,
  string,
  string,
  string,
  string,
  string,
  string,
  string,
];
export type Meta = {
  day: string;
  municipalities: Record<string, string>;
  titles: Record<string, string>;
  aliases: Record<string, string>;
  services: number;
  localCount: number;
  lawCount: number;
  billCount: number;
};
export type Model = {
  version: number;
  size: number;
  digest: string;
  terms: string[];
  weights: number[];
  projection: string;
  documents: string;
};
export type Match = { rows: Law[]; answer?: string; exact?: boolean };
const stop = new Set(
  "aan als ben bij dan dat deze die dit een het hoe heb hebben het hoeveel iemand jaar mijn met mag moet naar onder over staan vraag van voor wat welke wanneer wordt wil zou zijn zit tegen maken krijgen kan geld geldt doen doen waar lang waarom niet ook geen meer moet maar door per als vast bij jij mij zonder moet recht welke weten iemand staat".split(
    " ",
  ),
);
export const tokens = (s: string) =>
  Array.from(new Set(s.toLowerCase().match(/\p{L}{3,}/gu) ?? []))
    .filter((t) => !stop.has(t))
    .slice(0, 14);

export function scope(raw: string, info: Meta) {
  const q = raw.toLowerCase().replace(/\s+/g, " ").trim();
  const clean = " " + q.replace(/[^\p{L}0-9]+/gu, " ") + " ";
  const alias = Object.keys(info.aliases)
    .sort((a, b) => b.length - a.length)
    .find((k) => clean.includes(" " + k + " "));
  const bw = /\b(?:bw|burgerlijk wetboek)\b/.test(q);
  const citation =
    q.match(
      /\b(?:artikel|art\.?)\s*((?:[a-z] )?\d+[a-z]?(?:[.:]\d+[a-z]*)*)\b/,
    )?.[1] ?? q.match(/\b(?:[a-z] )?\d+[a-z]?(?:[.:]\d+[a-z]*)+\b/)?.[0];
  const book = bw && citation?.includes(":") ? citation.split(":")[0] : null;
  const law = book
    ? (info.aliases["boek " + book] ?? "unknown")
    : alias
      ? info.aliases[alias]
      : q.match(/\bbwbr\d{7}\b/)?.[0].toUpperCase();
  let art = book
    ? citation?.split(":")[1]
    : (citation ??
      (law
        ? q
            .replace(alias ?? law.toLowerCase(), "")
            .trim()
            .match(/^(?:[a-z] )?\d+[a-z]?$/)?.[0]
        : undefined));
  if (law === info.aliases.awb && art) art = art.replace(".", ":");
  if (
    law === info.aliases["aanwijzingen voor de regelgeving"] &&
    art &&
    /\baanwijzing\b/.test(q)
  )
    art = "aanwijzing " + art;
  if (
    art &&
    (/\bartikelen\b|\d[a-z]?\s*(?:,|en|of|tot en met)\s*(?:artikel\s+)?\d/.test(
      q,
    ) ||
      new Set(
        Object.keys(info.aliases)
          .filter((k) => clean.includes(" " + k + " "))
          .map((k) => info.aliases[k]),
      ).size > 1)
  )
    return { law: undefined, art: undefined, explicit: true };
  return { law, art, explicit: !!art || /\b(?:art\.?|artikel)\s+\d/.test(q) };
}

// Only show an explanation alongside the relevant provision and an identifiable passage.
const guides: [RegExp, string, string, string, string][] = [
  [
    /bezwaar|\bberoep\b|beroepschrift/i,
    "awb",
    "6:7",
    "bedraagt zes weken",
    "De algemene termijn voor bezwaar of beroep is zes weken. Controleer de termijn en de wijze van indienen op je besluit.",
  ],
  [
    /bezwaar|\bberoep\b|beroepschrift/i,
    "awb",
    "6:8",
    "op de voorgeschreven wijze is bekendgemaakt",
    "De termijn begint in beginsel op de dag na de voorgeschreven bekendmaking. Bekijk ook de uitzonderingen in dit artikel.",
  ],
  [
    /bezwaar|\bberoep\b|beroepschrift/i,
    "awb",
    "6:5",
    "de gronden van het",
    "Onderteken je brief. Vermeld je naam, adres, de datum, om welk besluit het gaat en waarom je het ermee oneens bent.",
  ],
  [
    /bezwaar|\bberoep\b|beroepschrift/i,
    "awb",
    "6:9",
    "Bij verzending per post",
    "Controleer of je brief op tijd aankomt. Bij verzending per post gelden aparte voorwaarden.",
  ],
  [
    /aanvraag|beslistermijn/i,
    "awb",
    "4:13",
    "een redelijke termijn",
    "Zoek eerst de wettelijke beslistermijn voor je aanvraag. Bij ontbreken daarvan geldt een redelijke termijn. Lees lid 2 over de acht weken en de mogelijke mededeling.",
  ],
  [
    /aanvraag/i,
    "awb",
    "4:2",
    "naam en het adres",
    "Onderteken je aanvraag en vermeld je naam, adres, de datum en het besluit dat je vraagt. Controleer ook welke stukken nodig zijn.",
  ],
  [
    /dakkapel/i,
    "bbl",
    "2.29",
    "voet van de dakkapel",
    "Voor de beschreven achter- en zijdakvlakken geldt onder meer een plat dak en maximaal 1,75 m hoogte vanaf de voet. Controleer ook de afstanden en de regels voor je locatie.",
  ],
  [
    /initiatiefwetsvoorstel/i,
    "rvotk",
    "9.21",
    "schriftelijk en ondertekend",
    "Als Kamerlid kun je alleen of samen met andere leden een initiatiefwetsvoorstel schriftelijk en ondertekend aan de Voorzitter sturen.",
  ],
  [
    /vakantie/i,
    "boek 7",
    "634",
    "vier maal de overeengekomen arbeidsduur",
    "Als je het hele jaar over je volledige arbeidsduur recht op loon had, bouw je in beginsel minimaal vier keer je wekelijkse arbeidsduur aan vakantie op.",
  ],
  [
    /proeftijd/i,
    "boek 7",
    "652",
    "ten hoogste twee maanden",
    "Een proeftijd moet schriftelijk zijn afgesproken. Bij een contract voor onbepaalde tijd is de maximale duur twee maanden. Voor tijdelijke contracten gelden andere regels.",
  ],
  [
    /huur/i,
    "boek 7",
    "271",
    "bij opzegging door de huurder",
    "Voor de huurder van woonruimte is de opzegtermijn in beginsel de tijd tussen twee afgesproken betaaldagen, minimaal één en maximaal drie maanden. Controleer of en wanneer je kunt opzeggen.",
  ],
  [
    /woo|documenten.*overheid|publieke informatie/i,
    "woo",
    "4.1",
    "mondeling of schriftelijk",
    "Een Woo-verzoek kan mondeling of schriftelijk. Gebruik voor elektronische verzending de manier die het bestuursorgaan aangeeft. Benoem de aangelegenheid of documenten.",
  ],
];
export function explain(row: Law, info: Meta) {
  return guides.find(
    ([, alias, nr, quote]) =>
      info.aliases[alias] === row[0] && nr === row[1] && row[3].includes(quote),
  )?.[4];
}
const synonyms: [RegExp, string][] = [
  [/vakantiedag/, "vakantie arbeidsduur werknemer"],
  [/opzegtermijn/, "opzegging termijn"],
  [/huurwoning/, "woonruimte huurder"],
  [/ontslag/, "arbeidsovereenkomst werkgever"],
  [/bezwaar/, "bezwaarschrift beroepschrift"],
  [/beledig/, "belediging beledigt"],
  [/alcohol.*(rij|auto)|(rij|auto).*alcohol/, "bestuurder alcoholgehalte"],
  [/verjaar/, "verjaring verjaart rechtsvordering"],
  [/trouw/, "huwelijk aangaan"],
  [/erft|erven/, "erfopvolging nalatenschap erfgenamen"],
  [/leerplicht/, "inschrijving leerplicht"],
  [/meningsuiting/, "gedachten gevoelens openbaren"],
  [/zorgverzekering/, "zorgverzekering verzekeringsplichtige"],
  [/nederlander/, "nederlanderschap verlening"],
  [/bier|wijn/, "alcoholhoudende drank verstrekken"],
  [/snelheid|hard.*rij/, "maximumsnelheid motorvoertuigen"],
  [/rente/, "wettelijke rente geldsom"],
  [/aow/, "ouderdomspensioen pensioengerechtigde leeftijd"],
  [/dienst.*werken/, "arbeidstijd jeugdige werknemer"],
];
function unpack(s: string) {
  return Int8Array.from(atob(s), (x) => x.charCodeAt(0));
}
export function engine(info: Meta, rows: Law[], model: Model) {
  const { size, terms, weights } = model,
    projection = unpack(model.projection),
    documents = unpack(model.documents);
  if (
    model.version !== 1 ||
    size < 1 ||
    projection.length !== terms.length * size ||
    documents.length !== rows.length * size ||
    weights.length !== terms.length
  )
    throw Error("Index");
  const vocabulary = new Map(terms.map((t, i) => [t, i]));
  const text = rows.map((r) => (r[2] + " " + r[3]).toLowerCase());
  const headings = rows.map((r) =>
    (r[2] + " " + r[7].split(" > ").at(-1)).toLowerCase(),
  );
  return (raw: string, hybrid = true): Match => {
    const q = raw.toLowerCase(),
      { law, art, explicit } = scope(q, info);
    if (explicit) {
      const selected = rows.filter(
        (r) => law === r[0] && art === r[1].toLowerCase(),
      );
      const lid = q.match(/\blid\s+(\d+)\b/)?.[1],
        part = q.match(/\bonder(?:deel)?\s+([a-z])\b/)?.[1];
      const found = selected.filter(
        (r) =>
          (!lid ||
            (r[5]
              ? r[5] === lid
              : r[3]
                  .split("\n")
                  .some((s) => s.trim().startsWith(lid + ". ")))) &&
          (!part ||
            (r[6]
              ? r[6] === part
              : r[3]
                  .split("\n")
                  .some((s) => s.trim().startsWith(part + ". ")))),
      );
      const answer =
        found.length === 1 && !lid && !part
          ? explain(found[0], info)
          : undefined;
      return { rows: found, exact: true, answer };
    }
    const words = tokens(q);
    const query = new Map(words.map((w) => [w, 1]));
    if (hybrid)
      for (const [pattern, extra] of synonyms)
        if (pattern.test(q))
          for (const t of extra.split(" "))
            if (!query.has(t)) query.set(t, 0.72);
    const v = new Float32Array(size);
    const scores = new Float32Array(rows.length);
    for (const [w, boost] of query) {
      const t = vocabulary.get(w);
      if (t !== undefined && hybrid)
        for (let k = 0; k < size; k++)
          v[k] += projection[t * size + k] * weights[t] * boost;
      const found: number[] = [];
      for (let i = 0; i < rows.length; i++)
        if (text[i].includes(w) || headings[i].includes(w)) found.push(i);
      const weight = boost * Math.log((rows.length + 1) / (found.length + 1));
      for (const i of found)
        scores[i] +=
          (weight *
            ((text[i].includes(w) ? 1 : 0) +
              (headings[i].includes(w) ? 0.55 : 0))) /
          (0.8 + 0.2 * Math.sqrt(text[i].length / 550));
    }
    const norm = Math.hypot(...v);
    const ranked: { i: number; score: number }[] = [];
    for (let i = 0; i < rows.length; i++) {
      if (law && rows[i][0] !== law) continue;
      let score = scores[i];
      if (!score) continue;
      if (norm) {
        let dot = 0;
        for (let j = 0; j < size; j++) dot += v[j] * documents[i * size + j];
        score += (6 * dot) / (norm * 127);
      }
      ranked.push({ i, score });
    }
    const priority: Law[] = [];
    if (hybrid) {
      const order = [...guides];
      if (
        /bezwaarschrift|indienen|staan|inhoud/.test(q) &&
        !/termijn|tijd|weken/.test(q)
      )
        order.unshift(guides[2]);
      if (/wanneer begint|vanaf wanneer/.test(q)) order.unshift(guides[1]);
      for (const [pattern, alias, nr, quote] of order) {
        if (!pattern.test(q) || (law && law !== info.aliases[alias])) continue;
        if (alias === "boek 7" && nr === "271" && !/opzeg|termijn/.test(q))
          continue;
        if (nr === "4:13" && !/beslis|termijn|reager|lang|tijd/.test(q))
          continue;
        const row = rows.find(
          (r) =>
            r[0] === info.aliases[alias] && r[1] === nr && r[3].includes(quote),
        );
        if (row) priority.push(row);
      }
    }
    const top = [
      ...new Set([
        ...priority,
        ...ranked
          .sort((a, b) => b.score - a.score)
          .slice(0, 16)
          .map((h) => rows[h.i]),
      ]),
    ].slice(0, 8);
    return {
      rows: top,
      answer: priority.length ? explain(priority[0], info) : undefined,
    };
  };
}
