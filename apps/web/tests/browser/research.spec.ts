import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("explicit research separates public terms, private question and cloud consent", async ({
  page,
}) => {
  const paper = {
    identifier: "kst-36571-2",
    soort: "Voorstel van wet",
    titel: "Testdocument",
    datum: "2024-06-11",
    url: "https://zoek.officielebekendmakingen.nl/kst-36571-2.html",
  };
  const quote = "Synthetische passage voor de test.";
  let searches = 0;
  let analyses = 0;
  await page.route("**/api/health", (route) =>
    route.fulfill({
      json: {
        status: "ok",
        db: "ok",
        configured_chat_modes: { local: false, cloud: true },
        cloud_processor: "Testprovider",
        default_chat_mode: "cloud",
        version: "test",
      },
    }),
  );
  await page.route("**/api/kamer/zoeken", (route) => {
    searches++;
    expect(route.request().postDataJSON()).toEqual({
      internet: true,
      zoekterm: "36 571",
      alleen_voorstellen: true,
      peildatum: expect.any(String),
    });
    return route.fulfill({ json: [paper] });
  });
  await page.route("**/api/kamer/analyse", (route) => {
    analyses++;
    expect(route.request().postDataJSON()).toMatchObject({
      internet: true,
      mode: "cloud",
      cloud_toestemming: true,
      vraag: "Interne vraag",
      taak: "beslisnota",
      identifier: paper.identifier,
    });
    return route.fulfill({
      json: {
        internet_gebruikt: true,
        peildatum: "2026-10-31",
        meldingen: [],
        bronnen: [{ ...paper, label: "K1", passages: [quote] }],
        punten: [
          { tekst: "Testpunt", bewijs: [{ label: "K1", citaat: quote }] },
        ],
        concept: "Notitie ter beoordeling",
      },
    });
  });
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Controleer cloud modellen" }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "Kamerstukken onderzoeken" }).click();
  const panel = page.getByRole("dialog", { name: "Tweede Kamer" });
  await panel.getByLabel(/Dossiernummer/).fill("36 571");
  expect(searches).toBe(0);
  await panel.getByRole("button", { name: "Zoek online" }).click();
  await panel.getByRole("button", { name: /Testdocument/ }).click();
  await panel.getByLabel("Opdracht").selectOption("beslisnota");
  await panel.getByLabel("Vraag of instructie").fill("Interne vraag");
  const submit = panel.getByRole("button", {
    name: "Analyseer met online bronnen",
  });
  await expect(submit).toBeDisabled();
  expect(analyses).toBe(0);
  await panel.getByLabel(/Ik geef toestemming/).check();
  await submit.click();
  await expect(panel.getByText("Notitie ter beoordeling")).toBeVisible();
  await expect(panel.getByRole("link", { name: /K1/ })).toHaveAttribute(
    "href",
    paper.url,
  );
  await expect(panel.getByText("Online onderzoek · 31-10-2026")).toBeVisible();
  await expect(submit).toBeDisabled();
  expect([searches, analyses]).toEqual([1, 1]);
  const downloaded = page.waitForEvent("download");
  await panel
    .getByRole("button", { name: "Download met bronverwijzingen" })
    .click();
  const file = await downloaded;
  expect(file.suggestedFilename()).toBe("Wetvia-kst-36571-2-2026-10-31.txt");
  const stream = await file.createReadStream();
  let exported = "";
  for await (const chunk of stream) exported += chunk.toString();
  expect(exported).toContain(paper.url);
  expect(exported).toContain(quote);
  expect(exported).not.toContain("Interne vraag");
  const axe = await new AxeBuilder({ page }).include("dialog[open]").analyze();
  expect(
    axe.violations
      .filter((v) => ["serious", "critical"].includes(v.impact ?? ""))
      .map((v) => v.id),
  ).toEqual([]);
  await page.keyboard.press("Escape");
  await expect(panel).not.toBeVisible();
});
