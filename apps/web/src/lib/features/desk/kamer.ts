import type { Bill } from "./desk";

const root = "https://gegevensmagazijn.tweedekamer.nl/OData/v4/2.0/Document";
const calendar = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Europe/Amsterdam",
});
const kinds = ["Voorstel van wet", "Voorstel van wet (initiatiefvoorstel)"];
export function registration(r: Record<string, unknown>, day: string): Bill {
  if (
    r.Kamer !== 2 ||
    r.Verwijderd !== false ||
    typeof r.Id !== "string" ||
    !/^([\da-f]{8}-[\da-f]{4}-[\da-f]{4}-[\da-f]{4}-[\da-f]{12})$/i.test(
      r.Id,
    ) ||
    typeof r.Soort !== "string" ||
    !kinds.includes(r.Soort) ||
    typeof r.DocumentNummer !== "string" ||
    !/^\d{4}D\d{5,6}$/.test(r.DocumentNummer) ||
    typeof r.Titel !== "string" ||
    !r.Titel.trim() ||
    typeof r.DatumOntvangst !== "string" ||
    !/(Z|[-+]\d\d:\d\d)$/.test(r.DatumOntvangst)
  )
    throw Error("Registratie");
  const ontvangen = calendar.format(new Date(r.DatumOntvangst));
  if (ontvangen > day || ontvangen < day.slice(0, 4) + "-01-01")
    throw Error("Ontvangstdatum");
  const d =
    Array.isArray(r.Kamerstukdossier) && r.Kamerstukdossier.length === 1
      ? r.Kamerstukdossier[0]
      : null;
  const dossier =
    d?.Kamer === "Tweede Kamer" &&
    d.Verwijderd === false &&
    Number.isInteger(d.Nummer) &&
    /^\d{5}$/.test(String(d.Nummer))
      ? String(d.Nummer)
      : null;
  const suffix = d?.Toevoeging ?? "";
  const dossiernummer =
    dossier && !suffix
      ? dossier
      : dossier &&
          typeof suffix === "string" &&
          /^(?:[A-Z]{1,8}|\(R\d{1,6}\))$/.test(suffix)
        ? dossier + " " + suffix
        : null;
  const registratie = root + "(" + r.Id + ")";
  return {
    documentnummer: r.DocumentNummer,
    titel: r.Titel.trim(),
    soort: r.Soort,
    ontvangen,
    registratie,
    document: registratie + "/resource",
    dossiernummer,
    kamerstuk:
      dossier &&
      !suffix &&
      typeof r.Volgnummer === "number" &&
      Number.isInteger(r.Volgnummer) &&
      r.Volgnummer > 0 &&
      r.Volgnummer <= 9999
        ? "kst-" + dossier + "-" + r.Volgnummer
        : null,
  };
}
function midnight(day: string, offset: number) {
  const noon = Date.parse(day + "T12:00Z") + offset * 86400000;
  const utc = new Date(noon - 12 * 3600000);
  const hour = Number(
    new Intl.DateTimeFormat("nl-NL", {
      hour: "2-digit",
      hourCycle: "h23",
      timeZone: "Europe/Amsterdam",
    }).format(utc),
  );
  return new Date(+utc - hour * 3600000).toISOString().replace(".000Z", "Z");
}
// Only send the calendar window and pagination. Never send the search or a local filename.
export async function refreshBills(day: string) {
  const rows = new Map<string, Bill>();
  for (let skip = 0; skip <= 10000;) {
    const url = new URL(root);
    url.search = new URLSearchParams({
      $filter:
        "Kamer eq 2 and Verwijderd eq false and (" +
        kinds.map((k) => "Soort eq '" + k + "'").join(" or ") +
        ") and DatumOntvangst ge " +
        midnight(day.slice(0, 4) + "-01-01", 0) +
        " and DatumOntvangst lt " +
        midnight(day, 1),
      $orderby: "DatumOntvangst desc,DocumentNummer desc",
      $expand: "Kamerstukdossier",
      $top: "51",
      $skip: String(skip),
    }).toString();
    const res = await fetch(url, {
      credentials: "omit",
      referrerPolicy: "no-referrer",
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    if (!res.ok) throw Error("OData");
    const page = await res.json();
    if (page.error || !Array.isArray(page.value) || page.value.length > 51)
      throw Error("OData");
    const batch = page.value.slice(0, 50);
    for (const item of batch) {
      const bill = registration(item, day);
      if (rows.has(bill.documentnummer)) throw Error("Dubbel");
      rows.set(bill.documentnummer, bill);
    }
    if (page.value.length <= 50 && !page["@odata.nextLink"])
      return [...rows.values()];
    if (!batch.length) break;
    skip += batch.length;
  }
  throw Error("Onvolledige lijst");
}
