import { expect, it, vi, afterEach } from "vitest";
import { serviceRank, intent, filterBills } from "./desk";
import { registration, refreshBills } from "./kamer";
import { type Meta, engine, scope, type Law } from "./search";
const info: Meta = {
  day: "2026-12-13",
  services: 0,
  billCount: 0,
  lawCount: 1,
  localCount: 0,
  aliases: {
    awb: "BWBR0005537",
    "boek 7": "BWBR0005290",
    kieswet: "BWBR0004627",
    omgevingsregeling: "BWBR0045528",
  },
  titles: {},
  municipalities: {
    "'s-Gravenhage": "GM0518",
    Utrecht: "GM0344",
    "Utrechtse Heuvelrug": "GM1581",
  },
};
it("keeps the law and civil code book in a citation", () => {
  expect(scope("Art. 7:634 BW", info)).toMatchObject({
    law: info.aliases["boek 7"],
    art: "634",
  });
  expect(scope("artikel A 1 Kieswet", info)).toMatchObject({
    law: info.aliases.kieswet,
    art: "a 1",
  });
  expect(scope("artikel 6:7 Awb", info)).toMatchObject({
    law: info.aliases.awb,
    art: "6:7",
  });
});
const law: Law = [
  "BWBR0005537",
  "6:7",
  "",
  "De termijn voor het indienen van een bezwaar- of beroepschrift bedraagt zes weken.",
  "https://wetten.overheid.nl/",
  "",
  "",
  "",
];
const model = {
  version: 1,
  digest: "",
  size: 1,
  terms: ["bezwaar"],
  weights: [1],
  projection: "fw==",
  documents: "fw==",
};
it("does not substitute a different law or number", () => {
  const search = engine(info, [law], model);
  expect(search("Artikel 6:7 Awb").answer).toContain("zes weken");
  expect(search("Artikel 7.12 Omgevingsregeling").rows).toEqual([]);
  expect(search("Artikel 6:7").rows).toEqual([]);
  expect(search("xylophoonxyz").rows).toEqual([]);
  expect(() => engine(info, [law, law], model)).toThrow();
});
it("withholds summaries when the supporting words are absent", () => {
  const copy: Law = [...law];
  copy[3] = "Testfixture";
  expect(engine(info, [copy], model)("artikel 6:7 Awb").answer).toBeUndefined();
});
it("routes a local activity without reusing a previous municipality", () => {
  expect(intent("Buurtfeest in Den Haag", info)).toMatchObject({
    page: "permit",
    city: "'s-Gravenhage",
    topic: "buurtfeest",
  });
  expect(intent("Dakkapel in Utrechtse Heuvelrug", info).city).toBe(
    "Utrechtse Heuvelrug",
  );
  expect(intent("Waar mag ik een boom kappen?", info).city).toBe("");
  expect(intent("Bezwaar tegen een omgevingsvergunning", info).page).toBe(
    "law",
  );
  expect(intent("Hoe dien ik een initiatiefwetsvoorstel in?", info).page).toBe(
    "kamer",
  );
});
const row = {
  Id: "2254e78f-9b36-47fd-a945-4e5ad5ac8913",
  Kamer: 2,
  Verwijderd: false,
  Soort: "Voorstel van wet (initiatiefvoorstel)",
  DocumentNummer: "2026D64816",
  Titel: "Testregistratie",
  DatumOntvangst: "2026-01-01T23:15:00Z",
  Kamerstukdossier: [
    {
      Kamer: "Tweede Kamer",
      Nummer: 37095,
      Toevoeging: "(R2234)",
      Verwijderd: false,
    },
  ],
};
it("checks origin fields and uses the Dutch receipt day", () => {
  const bill = registration(row, info.day);
  expect(bill.ontvangen).toBe("2026-01-02");
  expect(bill.dossiernummer).toBe("37095 (R2234)");
  expect(bill.kamerstuk).toBeNull();
  expect(filterBills([bill], "37 095", true, "", "")).toHaveLength(1);
  expect(filterBills([bill], "", true, "", "2026-01-01")).toHaveLength(0);
  for (const change of [
    { Id: "javascript:alert(1)" },
    { Kamer: 1 },
    { Verwijderd: true },
    { Soort: "Brief" },
    { DatumOntvangst: "2026-01-01" },
  ])
    expect(() => registration({ ...row, ...change }, info.day)).toThrow();
});
afterEach(() => {
  vi.unstubAllGlobals();
});
it("rejects incomplete pages and never follows an external nextLink", async () => {
  const get = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json({
        value: [row],
        "@odata.nextLink": "https://example.test/",
      }),
    )
    .mockResolvedValueOnce(Response.json({ value: [row] }));
  vi.stubGlobal("fetch", get);
  await expect(refreshBills(info.day)).rejects.toThrow("Dubbel");
  expect(get.mock.calls[1][0].origin).toBe(
    "https://gegevensmagazijn.tweedekamer.nl",
  );
  expect(get.mock.calls[1][0].searchParams.get("$skip")).toBe("1");
});

it("prioritises the street party form before ancillary services", () => {
  const rank = (title: string) => serviceRank("buurtfeest", title, [], "");
  expect(rank("Straatfeest, melding doen")).toBeGreaterThan(
    rank("Evenement, vergunning aanvragen"),
  );
  expect(rank("Evenement, vergunning aanvragen")).toBeGreaterThan(
    rank("Evenement, stroompunt aanvragen"),
  );
  expect(rank("Parkeervergunning")).toBe(0);
});
