import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
test("onderzoeksruimte vraagt apart toestemming voor het Kamerregister", async ({
  page,
}) => {
  await page.route("**/api/vergunning/gemeenten", (r) =>
    r.fulfill({
      json: { gemeenten: {}, regelingen: [], peildatum: "2026-12-13" },
    }),
  );
  await page.route("**/api/stappenplan", (r) =>
    r.fulfill({
      json: {
        route: "initiatiefwetsvoorstel",
        stappen: [
          {
            id: "test",
            actie: "Teststap",
            citaat: "Testcitaat",
            bron: "https://example.test/",
          },
        ],
        gecontroleerd_op: "2026-12-13",
        aandachtspunt: "Test",
      },
    }),
  );
  const requests: string[] = [];
  await page.route("**/api/kamer/voorstellen", (r) => {
    requests.push(r.request().postData() ?? "");
    return r.fulfill({
      json: { overgeslagen: 0, volgende_offset: null, voorstellen: [] },
    });
  });
  await page.goto("/onderzoek");
  await page.getByRole("button", { name: "Tweede Kamer", exact: true }).click();
  await page.getByLabel("Vraag of zoekterm").fill("gevoelige zoekterm");
  expect(requests).toEqual([]);
  await page
    .getByRole("button", { name: "Actualiseer via Tweede Kamer" })
    .click();
  await expect(page.getByText("0 resultaten")).toBeVisible();
  expect(requests).toHaveLength(1);
  expect(requests[0]).not.toContain("gevoelige");
  expect(JSON.parse(requests[0]).internet).toBe(true);
  await page.getByRole("button", { name: "Indienen als Kamerlid" }).click();
  await page.getByText("Teststap").click();
  await expect(page.getByText("1 van 1 stappen afgerond")).toBeVisible();
  const scan = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(scan.violations).toEqual([]);
});
