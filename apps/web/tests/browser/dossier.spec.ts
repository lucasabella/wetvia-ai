import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import type { components } from "@wetvia/api-client";

test("explore a dossier, check a vote and refresh a local watch without sending chat text", async ({
  page,
}) => {
  const paper = {
    identifier: "kst-36571-2",
    soort: "Voorstel van wet",
    titel: "Testdossier",
    datum: "2024-06-11",
    url: "https://zoek.officielebekendmakingen.nl/kst-36571-2.html",
  };
  const graph: components["schemas"]["Dossier"] = {
    basis: paper.identifier,
    titel: paper.titel,
    nummer: "36571",
    peildatum: "2026-12-11",
    internet_gebruikt: true,
    meldingen: [],
    knopen: [
      {
        id: paper.identifier,
        soort: "voorstel",
        titel: paper.soort,
        datum: paper.datum,
        url: paper.url,
        detail: "Testdossier",
      },
      {
        id: "kst-36571-10",
        soort: "amendement",
        titel: "Testamendement",
        datum: "2025-01-03",
        url: "https://zoek.officielebekendmakingen.nl/kst-36571-10.html",
        detail: "Testdossier",
      },
    ],
    relaties: [
      {
        van: paper.identifier,
        naar: "kst-36571-10",
        verband: "zelfde dossier",
        bron: paper.url,
      },
    ],
  };
  let requests = 0;
  let modelCalls = 0;
  await page.route("**/api/health", (route) =>
    route.fulfill({
      json: {
        status: "ok",
        db: "ok",
        configured_chat_modes: { local: true, cloud: false },
        default_chat_mode: "local",
        version: "test",
      },
    }),
  );
  await page.route("**/api/kamer/zoeken", (route) =>
    route.fulfill({ json: [paper] }),
  );
  await page.route("**/api/kamer/analyse", (route) => {
    modelCalls++;
    return route.abort();
  });
  await page.route("**/api/kamer/dossier", (route) => {
    requests++;
    expect(route.request().postDataJSON()).toEqual({
      internet: true,
      identifier: paper.identifier,
      peildatum: expect.any(String),
    });
    if (requests === 2) {
      graph.knopen.push({
        id: "test-vote",
        soort: "stemming",
        titel: "Testuitslag",
        datum: "2025-02-01",
        url: "https://gegevensmagazijn.tweedekamer.nl/",
        detail: "Synthetische gegevens",
      });
      graph.relaties.push({
        van: "kst-36571-10",
        naar: "test-vote",
        verband: "uitslag Tweede Kamer",
        bron: "https://gegevensmagazijn.tweedekamer.nl/",
      });
    }
    return route.fulfill({ json: graph });
  });
  await Promise.all([page.waitForResponse("**/api/health"), page.goto("/")]);
  const open = page.getByRole("button", { name: "Kamerstukken onderzoeken" });
  await open.click();
  const panel = page.getByRole("dialog", { name: "Tweede Kamer" });
  await panel.getByLabel(/Dossiernummer/).fill("36571");
  await panel.getByRole("button", { name: "Zoek online" }).click();
  await panel.getByRole("button", { name: /Testdossier/ }).click();
  await panel
    .getByLabel("Vraag of instructie")
    .fill("Vertrouwelijke testvraag");
  expect(requests).toBe(0);
  await panel
    .getByRole("button", { name: "Bekijk verbanden en tijdlijn" })
    .click();
  await panel.getByRole("button", { name: "Volg in deze browser" }).click();
  await expect(
    panel.getByRole("button", { name: "Niet meer volgen" }),
  ).toBeVisible();
  expect(
    await page.evaluate(() => localStorage.getItem("wetvia.dossiers.v1")),
  ).not.toContain("Vertrouwelijke");
  await page.keyboard.press("Escape");
  await Promise.all([page.waitForResponse("**/api/health"), page.reload()]);
  await open.click();
  await expect(panel.getByText("Gevolgde dossiers")).toBeVisible();
  expect(requests).toBe(1);
  await panel
    .getByRole("button", { name: "Dossier 36571 online vernieuwen" })
    .click();
  await panel
    .getByRole("button", { name: "Bekijk wijzigingen in tijdlijn" })
    .click();
  await panel.getByRole("button", { name: /Testuitslag/ }).click();
  await expect(panel.getByText("Betreft Stuk 10")).toBeVisible();
  await expect(
    panel.getByRole("link", { name: "Open officiële bron" }),
  ).toHaveAttribute("href", "https://gegevensmagazijn.tweedekamer.nl/");
  await panel.getByRole("button", { name: /Testamendement/ }).click();
  await expect(
    panel.getByText("Testamendement", { exact: true }),
  ).toBeVisible();
  await panel.getByRole("button", { name: "Markeer als bekeken" }).click();
  await expect(panel.getByText(/0 nieuwe of gewijzigde/)).toBeVisible();
  const axe = await new AxeBuilder({ page }).include("dialog[open]").analyze();
  expect(
    axe.violations
      .filter((v) => ["serious", "critical"].includes(v.impact ?? ""))
      .map((v) => v.id),
  ).toEqual([]);
  await panel.getByRole("button", { name: "Analyseer dit stuk" }).click();
  await expect(panel.getByLabel("Opdracht")).toHaveValue("dossier");
  await expect(panel.getByRole("link", { name: /kst-36571-10/ })).toBeVisible();
  expect(requests).toBe(2);
  expect(modelCalls).toBe(0);
});
