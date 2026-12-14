import { chromium, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { once } from "node:events";

// Serve only the packaged bytes. No API, model server or access to the project tree.
const html = await readFile(process.argv[2]);
const server = createServer((req, res) => {
  if (req.url !== "/") {
    res.writeHead(404).end();
    return;
  }
  res.writeHead(200, { "content-type": "text/html; charset=utf-8" }).end(html);
}).listen(0, "127.0.0.1");
await once(server, "listening");
const base = "http://127.0.0.1:" + server.address().port + "/";
let browser;
try {
  browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
  });
  for (const width of [1366, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 860 } });
    const problems = [];
    page.on("pageerror", (error) => problems.push(error.message));
    const connections = [];
    await page.route("**/*", (route) => {
      const url = route.request().url();
      if (url === base) return route.continue();
      connections.push(url);
      return route.abort();
    });
    await page.goto(base);
    const button = (name) => page.getByRole("button", { name, exact: true });
    const ask = async (text) => {
      const box = page.getByLabel("Vraag of zoekterm");
      await box.fill(text);
      await box.press("Enter");
    };
    await ask("Hoeveel tijd heb ik om bezwaar te maken?");
    await expect(page.locator("blockquote").first()).toContainText("zes weken");
    await ask("Artikel 7.12 Omgevingsregeling");
    await expect(page.getByText("Onvoldoende onderbouwing")).toBeVisible();
    await button("Vraag stellen").click();
    await ask("Ik wil een buurtfeest in Utrecht organiseren");
    await expect(page.locator(".service a").first()).toContainText(
      /straatfeest|buurtfeest|evenement/i,
    );
    await expect(page.locator("details").first()).toBeVisible();
    await ask("Welke documenten heb ik nodig voor een dakkapel?");
    await page.getByLabel("Wat zegt").selectOption("aanvraag");
    await page
      .getByRole("combobox", { name: "Activiteit", exact: true })
      .selectOption("technische_bouwactiviteit");
    await expect(page.getByText("Alle geselecteerde artikelen")).toBeVisible();
    const check = page
      .locator("section.box")
      .filter({ hasText: "Gegevens en bijlagen" })
      .getByRole("checkbox")
      .first();
    await check.check();
    const [file] = await Promise.all([
      page.waitForEvent("download"),
      button("Bewaar documentenlijst als tekst").click(),
    ]);
    const text = await readFile(await file.path(), "utf8");
    expect(text).toContain("[x]");
    expect(text).toContain("https://wetten.overheid.nl/");
    await page.getByLabel("Wat zegt").selectOption("melding");
    await expect(
      page.getByText("Gegevens en bijlagen", { exact: true }),
    ).toHaveCount(0);
    await ask("Hoe dien ik een initiatiefwetsvoorstel in?");
    await expect(page.getByText("Zelf een voorstel indienen")).toBeVisible();
    await button("Voorstellen bekijken").click();
    const label = page.locator(".box:visible .tag").first();
    await expect(label).toContainText("Meegeleverd");
    expect(connections).toEqual([]);
    await button("Actualiseer via Tweede Kamer").click();
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(label).toContainText("Meegeleverd");
    expect(connections).toHaveLength(1);
    expect(new URL(connections[0]).hostname).toBe(
      "gegevensmagazijn.tweedekamer.nl",
    );
    expect(decodeURIComponent(connections[0])).not.toContain("dien ik");
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
    expect(problems).toEqual([]);
    console.log(width, "OK");
    await page.close();
  }
} finally {
  await browser?.close();
  server.close();
}
