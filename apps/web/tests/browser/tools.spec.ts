import { expect, test, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const answer = {
  status: "onzeker",
  bewijs: [],
  samenvatting: "Synthetische samenvatting van de opzoeking.",
  punten: [],
  voorbehouden: ["Synthetisch voorbehoud."],
  vervolgstappen: [
    { tekst: "Synthetische vervolgstap", url: "https://example.test/stap" },
  ],
  peildatum: "2026-12-13",
  verifier_notes: [],
};

async function openApp(page: Page): Promise<unknown[]> {
  // Only cloud is configured and no consent was given: a lookup still works.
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
  const requests: unknown[] = [];
  await page.route("**/api/chat", (route) => {
    const body = route.request().postDataJSON() as Record<string, unknown>;
    requests.push(body);
    const extra = body.stappenplan
      ? {
          stappenplan: {
            route: "initiatiefwetsvoorstel",
            gecontroleerd_op: "2026-12-13",
            aandachtspunt: "Synthetisch aandachtspunt.",
            loket: null,
            volgende_stap: "test",
            stappen: [
              {
                id: "test",
                actie: "Synthetische eerste stap",
                citaat: "Synthetisch citaat",
                bron: "https://example.test/bron",
              },
            ],
          },
        }
      : {
          lokale_regels: {
            peildatum: "2026-12-13",
            opgehaald_op: "2026-12-13T08:00:00Z",
            gemeente: "Utrecht",
            code: "GM0344",
            totaal: 1,
            meldingen: [],
            regelingen: [],
            treffers: [
              {
                kop: "Synthetisch artikel over straatfeesten",
                pad: "Hoofdstuk 2",
                structuur: "artikel",
                tekst: "Synthetische bepaling.",
                bron: {
                  identifier: "CVDR1_1",
                  gemeente: "Utrecht",
                  code: "GM0344",
                  titel: "Synthetische APV",
                  url: "https://example.test/apv",
                  vanaf: "2026-01-01",
                  tot_exclusief: null,
                  gewijzigd: "2026-01-01",
                  artikelen: 1,
                  categorie: "algemene verordening",
                },
              },
            ],
          },
        };
    const events = [
      { type: "sources", sources: [] },
      { type: "answer", answer, ...extra },
      { type: "done" },
    ];
    return route.fulfill({
      headers: { "content-type": "text/event-stream; charset=utf-8" },
      body: events
        .map((e) => `event: ${e.type}\ndata: ${JSON.stringify(e)}\n\n`)
        .join(""),
    });
  });
  await page.route("**/api/vergunning/gemeenten", (route) =>
    route.fulfill({
      json: {
        peildatum: "2026-12-13",
        opgehaald_op: "2026-12-13T08:00:00Z",
        gemeenten: { Utrecht: "GM0344" },
        regelingen: [],
      },
    }),
  );
  await page.route("**/api/loketten/organisaties", (route) =>
    route.fulfill({ status: 503, json: { detail: "niet geladen" } }),
  );
  await page.goto("/");
  await expect(
    page.getByRole("form", { name: "Stel een vraag" }),
  ).toHaveAttribute("aria-busy", "false");
  return requests;
}

test("a step plan is shown in the chat without a model", async ({ page }) => {
  const requests = await openApp(page);
  await page.getByRole("button", { name: "Stappenplan" }).click();
  const dialog = page.getByRole("dialog", { name: "Stappenplan" });
  await dialog
    .getByLabel("Waar wilt u hulp bij?")
    .selectOption("initiatiefwetsvoorstel");
  await dialog.getByRole("button", { name: "Zet in de chat" }).click();

  const result = page.getByRole("region", { name: "Resultaat" });
  await expect(result.getByText("Synthetische eerste stap")).toBeVisible();
  await expect(page.getByText("Dit weet ik niet zeker.")).toHaveCount(0);
  await expect(page.getByText("Synthetische vervolgstap")).toHaveCount(0);
  await expect(
    page.getByRole("dialog", { name: /Cloud/ }).filter({ visible: true }),
  ).toHaveCount(0);
  expect(requests).toHaveLength(1);
  expect(requests[0]).toMatchObject({
    stappenplan: { route: "initiatiefwetsvoorstel", uitkomst: "onbekend" },
  });

  const scan = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(scan.violations).toEqual([]);
});

test("local rules use the date of the loaded index", async ({ page }) => {
  const requests = await openApp(page);
  await page.getByRole("button", { name: "Gemeente en loket" }).click();
  const dialog = page.getByRole("dialog", { name: "Gemeente en loket" });
  await dialog.getByLabel("Gemeente").fill("utrecht");
  await dialog.getByLabel("Onderwerp").fill("straatfeest");
  await dialog.getByRole("button", { name: "Zet in de chat" }).click();

  await expect(
    page.getByText("Synthetisch artikel over straatfeesten"),
  ).toBeVisible();
  expect(requests[0]).toMatchObject({
    peildatum: "2026-12-13",
    lokale_regels: {
      gemeente: "utrecht",
      zoekterm: "straatfeest",
      peildatum: "2026-12-13",
    },
  });

  await page.getByRole("button", { name: "Gemeente en loket" }).click();
  await dialog.getByText("Loketpagina's", { exact: true }).click();
  await expect(
    dialog.getByText("Loketpagina's zijn op deze server niet geladen."),
  ).toBeVisible();
  await expect(
    dialog.getByRole("button", { name: "Zet in de chat" }),
  ).toBeDisabled();
});
