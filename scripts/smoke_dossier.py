"""Run after the static build with Playwright and Chromium installed."""

import shutil
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

build = Path(__file__).resolve().parents[1] / "apps/web/build"
handler = partial(SimpleHTTPRequestHandler, directory=str(build))
with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for width in [1440, 390]:
        page = browser.new_page(viewport={"width": width, "height": 975})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error, dest=errors: dest.append(str(error)))
        page.goto(f"http://127.0.0.1:{server.server_port}/", wait_until="networkidle")
        expect(page.get_by_role("heading", name="Hoe Wetvia werkt")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("link", name="Stel een vraag").click()
        expect(page.get_by_role("heading", name="Kamerchat", exact=True)).to_be_visible()
        page.get_by_role("button", name="Filters", exact=True).click()
        page.get_by_role("combobox", name="Spreker").fill("Beck")
        page.get_by_role("option", name="Beckerman").click()
        page.get_by_role("button", name="Gereed").click()
        expect(page.get_by_text("spreker: Beckerman", exact=True)).to_be_visible()
        field = page.locator("#chat-invoer")
        field.fill("Wat zei Beckerman over de huurverhoging?")
        field.press("Enter")
        answer = page.locator("ol[aria-label='Gesprek'] article").first
        expect(answer).to_contain_text("huurbevriezing")
        page.get_by_role("button", name="Citaat 1: Beckerman").click()
        source = page.locator("article[id^='bron-']").first
        expect(source).to_be_focused()
        expect(source).to_contain_text("19 december 2023")
        expect(source).to_contain_text("huurverhoging")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.keyboard.press("Escape")
        expect(source).not_to_be_visible()
        page.reload()
        expect(answer).to_contain_text("huurbevriezing")
        page.get_by_role("button", name="Nieuw gesprek").click()
        expect(answer).not_to_be_visible()
        page.keyboard.press("Control+k")
        search = page.get_by_role("searchbox", name="Gesprekken zoeken")
        expect(search).to_be_focused()
        search.fill("dakkapellen")
        expect(page.get_by_text("Geen gesprekken gevonden.")).to_be_visible()
        search.fill("Beckerman")
        page.get_by_role("navigation", name="Gesprekken").get_by_role(
            "button", name="Wat zei Beckerman over de huurverhoging?", exact=True
        ).click()
        expect(answer).to_contain_text("huurbevriezing")
        if width < 800:
            page.get_by_role("button", name="Gesprekken openen").click()
        page.get_by_role("link", name="Wetvia").click()
        page.get_by_role("link", name="Huurdossier", exact=True).click()
        expect(page.locator(".question")).to_have_count(5)
        page.locator(".question").first.click()
        page.get_by_label("Toon bron 2").click()
        expect(page.locator("blockquote")).to_contain_text("verloop van de huurtijd")
        page.reload()
        expect(page.locator("h1")).to_contain_text("tijdelijk huurcontract")
        page.get_by_role("textbox").fill("studenten")
        page.get_by_role("button", name="Zoeken").click()
        expect(page.locator("blockquote").first).to_contain_text("studie")
        page.get_by_role("textbox").fill("dakkapel")
        page.get_by_role("textbox").press("Enter")
        expect(page.get_by_text("Onvoldoende informatie")).to_be_visible()
        page.get_by_role("link", name="Tijdlijn", exact=True).click()
        page.get_by_role("button", name="Overgangsrecht").click()
        expect(page.locator("blockquote").first).to_contain_text("artikelen 249")
        page.get_by_role("link", name="Bronnen", exact=True).click()
        page.locator("select").select_option(index=3)
        expect(page.locator("article")).to_have_count(1)
        page.get_by_role("link", name="Benchmark").click()
        page.locator(".meter").nth(2).click()
        page.locator("#threshold").press("End")
        expect(page.locator(".metrics dd").first).to_have_text("0%")
        page.get_by_text("Herstel drempel").click()
        page.locator(".row").first.click()
        expect(page.locator("article").first).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        print("passed", width)
        page.close()
    browser.close()
    server.shutdown()
