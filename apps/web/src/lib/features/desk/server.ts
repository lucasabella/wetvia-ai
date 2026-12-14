import { createWetviaClient } from "@wetvia/api-client";
import { env } from "$env/dynamic/public";
import { today, type Provider, type Bill, type Schema } from "./desk";
const api = createWetviaClient({
  baseUrl: env.PUBLIC_API_BASE_URL?.trim() || "",
});
function required<T>(data: T | undefined) {
  if (!data) throw Error("Geen gegevens");
  return data;
}
export const server: Provider = {
  offline: false,
  async init() {
    const { data } = await api.GET("/api/vergunning/gemeenten");
    return {
      day: data?.peildatum ?? today(),
      municipalities: data?.gemeenten ?? {},
      titles: {},
      aliases: {},
      localCount: data?.regelingen.reduce((n, x) => n + x.artikelen, 0) ?? 0,
      lawCount: 0,
      services: 0,
      billCount: 0,
    };
  },
  async guide(route, uitkomst) {
    return required(
      (
        await api.POST("/api/stappenplan", {
          body: { route, uitkomst, afgerond: [] },
        })
      ).data,
    );
  },
  async review(activiteit, peildatum) {
    return required(
      (
        await api.POST("/api/vergunning/documenten", {
          body: { activiteit, peildatum, bekeken: [] },
        })
      ).data,
    );
  },
  async local(city, zoekterm, info) {
    const body = { zoekterm, peildatum: info.day, aantal: 6 };
    const [rules, services] = await Promise.all([
      city
        ? api.POST("/api/vergunning/lokaal", {
            body: { ...body, gemeente: city },
          })
        : undefined,
      api.POST("/api/loketten/zoeken", {
        body: { ...body, gemeente: city || null },
      }),
    ]);
    return {
      rules: rules?.data?.treffers ?? [],
      sources: rules?.data?.regelingen ?? [],
      services: services.data?.loketten ?? [],
      notes: [
        ...(city
          ? (rules?.data?.meldingen ?? ["Lokale regels niet beschikbaar."])
          : []),
        ...(services.data?.meldingen ?? ["Loketten niet beschikbaar."]),
      ],
    };
  },
  async search(q, info) {
    const query = { q, peildatum: info.day, k: 12 };
    const primary = await api.GET("/api/search", { params: { query } });
    const response =
      primary.response.status === 503
        ? await api.GET("/api/search", {
            params: { query: { ...query, mode: "fts" } },
          })
        : primary;
    return {
      rows: required(response.data).results.map(({ source }) => {
        const m = source.metadata;
        return [
          m.regeling_titel,
          m.artikel,
          m.opschrift ?? "",
          source.tekst,
          m.bron_url,
          m.lid ?? "",
          m.onderdeel ?? "",
          m.kop_pad,
        ];
      }),
    };
  },
  async bills(peildatum, refresh) {
    if (!refresh) return [];
    const list: Bill[] = [];
    for (let offset: number | null = 0; offset !== null;) {
      const page: Schema["VoorstellenPagina"] = required(
        (
          await api.POST("/api/kamer/voorstellen", {
            body: {
              internet: true as const,
              vanaf: peildatum.slice(0, 4) + "-01-01",
              peildatum,
              aantal: 50,
              alleen_initiatief: false,
              offset,
            },
          })
        ).data,
      );
      if (page.overgeslagen) throw Error("Onvolledige lijst");
      list.push(...page.voorstellen);
      offset = page.volgende_offset;
    }
    if (new Set(list.map((b) => b.documentnummer)).size !== list.length)
      throw Error("Dubbel");
    return list;
  },
};
