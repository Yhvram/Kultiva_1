"""Run with python -m scripts.public_qa [evidence-directory] [browser ...]. Local only."""
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright


def check(browser, origin, evidence):
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.set_default_timeout(6000)
    payloads, errors = [], []
    page.on("pageerror", lambda err: errors.append(str(err)))

    def intercept(route):
        req = route.request
        if not req.url.startswith(origin + "/"):
            return route.abort()
        if req.method == "GET":
            return route.continue_()
        assert req.url == origin + "/api/v1/inquiries"
        payloads.append(req.post_data_json)
        route.fulfill(status=201, json={"id": 123})

    page.route("**/*", intercept)
    area = page.locator('[name=area]')
    unit = page.locator('#unit')
    monthly = page.locator('#monthly')
    page.goto(origin + "/#pricing")
    page.wait_for_function("document.querySelector('#monthly').textContent.includes('1,000')")
    unit.select_option(index=1)
    area.fill("1.5")
    values = []
    for i in range(3):
        if i:
            unit.select_option(index=i-1)
        values.append(area.input_value())
        if evidence:
            page.locator("#pricing").screenshot(path=evidence / f"area-{i}.png")
    unit.select_option(index=0)
    area.fill("1.234")
    invalid = [monthly.inner_text()]
    unit.select_option(index=1)
    invalid.append(monthly.inner_text())
    page.click(".preferences")
    page.select_option("[name=language]", "te")
    page.click("dialog button")
    page.goto(origin + "/app/farmer.html")
    page.wait_for_selector("#reading:not(:empty)")
    if evidence:
        page.screenshot(path=evidence / "telugu.png", full_page=True)
    print("Round trip", values, "invalid", invalid, "demo", page.inner_text("#simulation-result"),
          "English labels", [s for s in ("Soil node", "Example") if s in page.inner_text("body")], flush=True)
    assert values[-1] == "1.5" and invalid[0] == "—" and invalid[1] == "—"
    for width in [320, 390, 1280]:
        page.set_viewport_size({"width": width, "height": 850})
        for lang in ["te", "hi", "en"]:
            page.click(".preferences")
            page.select_option("[name=language]", lang)
            page.click("dialog button")
            page.reload()
            assert page.locator("html").get_attribute("lang") == lang
            assert "SN-02" in page.inner_text("#devices")
            if lang != "en":
                for text in ["Soil node", "Example", "Dec 2026", "Published", "405.0", "95.9"]:
                    assert text not in page.inner_text("body"), text
            for n, hours in [(1, 1), (0, 2), (2, 0)]:
                page.locator(".field-map button").nth(n).click()
                assert str(hours) in page.inner_text("#reading")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.goto(origin + "/#pricing")
            page.wait_for_function("!document.querySelector('#unit').disabled")
            unit.select_option("ha")
            area.fill("0.01")
            assert monthly.inner_text() == "—"
            area.fill("0.1")
            assert monthly.inner_text() == "₹24.71"
            unit.select_option("ac")
            assert area.input_value() == "0.2471053815" and monthly.inner_text() == "₹24.71"
            unit.select_option("ha")
            assert area.input_value() == "0.1"
            unit.focus()
            page.keyboard.press("Tab")
            assert area.evaluate("el => el === document.activeElement")
            # On macOS WebKit, Option-Tab includes non-text form controls.
            page.keyboard.press("Alt+Tab" if browser.browser_type.name == "webkit" else "Tab")
            assert page.locator('[value=digital_twin]').evaluate("el => el === document.activeElement")
            page.keyboard.press("ArrowDown")
            assert monthly.inner_text() == "₹61.78"
            assert page.inner_text("#selected") == page.inner_text("#quote .button-primary")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.goto(origin + "/app/farmer.html")
    for path in ["/", "/app/about.html"]:
        page.goto(origin + path)
        descriptions, intros = set(), set()
        for lang in ["hi", "te", "en"]:
            page.click(".preferences")
            page.select_option("[name=language]", lang)
            page.click("dialog button")
            desc = page.locator('meta[name=description]').get_attribute("content")
            assert "robotics" not in desc
            descriptions.add(desc)
            if path == "/":
                intros.add(page.inner_text(".plans label:last-child strong"))
                page.fill("[name=area]", "1.234")
                assert "2" in page.inner_text("#area-error")
            else:
                intros.add(page.inner_text(".story-copy p:first-child"))
        assert len(descriptions) == len(intros) == 3
    for path in ["/", "/index.html"]:
        page.goto(origin + path)
        assert page.locator('link[rel=canonical]').evaluate_all("els=>els.map(e=>e.href)") == ["https://www.cultinex.in/"]
    page.goto(origin + "/app/about.html")
    for anchor in ["pricing", "platform", "quote", "faq"]:
        page.click(f'a[href="/#{anchor}"]')
        page.wait_for_url(origin + "/#" + anchor)
        assert page.url == origin + "/#" + anchor and page.locator("#" + anchor).count()
        page.goto(origin + "/app/about.html")
    page.route("**/api/v1/pricing", lambda r: r.fulfill(status=503))
    page.goto(origin + "/")
    page.wait_for_selector("#retry")
    page.unroute("**/api/v1/pricing")
    page.click("#retry")
    page.wait_for_function("document.querySelector('#monthly').textContent.includes('1,000')")
    unit.focus()
    page.keyboard.press("Tab")
    assert area.evaluate("el=>el===document.activeElement && getComputedStyle(el).outlineStyle!=='none'")
    assert page.locator("#area-error").get_attribute("role") == "status"
    assert page.locator(".totals").get_attribute("aria-live") == "polite"
    for idx, bad in enumerate([["", "0", "-1", "1.234", "1000000.01"],
                               ["", "0", "-1", "0.00404", "0.123456", "404685.64225"]]):
        area.fill("1")
        unit.select_option(index=idx)
        for val in bad:
            area.fill(val)
            assert monthly.inner_text() == "—" and page.inner_text("#area-error")
    for key, equivalent in [("ac", "1"), ("sqft", "43560"), ("sqyd", "4840"),
                            ("gunta", "40"), ("cent", "100")]:
        area.fill("1")
        unit.select_option(key)
        area.fill(equivalent)
        page.check('input[value="digital_twin"]')
        assert monthly.inner_text() == "₹100.00"
        page.fill("[name=full_name]", "Local QA")
        page.fill("[name=email]", "local@example.org")
        page.click("#quote .button-primary")
        page.wait_for_function("document.querySelector('#feedback').textContent.includes('123')")
        assert payloads[-1]["area_unit"] == key and payloads[-1]["area"] == equivalent
    area.fill("1.50")
    unit.select_option("gunta")
    assert area.input_value() == "60" and monthly.inner_text() == "₹150.00"
    page.check('[value=automation]')
    page.fill("[name=full_name]", "Local QA")
    page.fill("[name=email]", "local@example.org")
    page.click("#quote .button-primary")
    page.wait_for_function("document.querySelector('#feedback').textContent.includes('123')")
    assert payloads[-1]["area"] == "1.50" and payloads[-1]["area_unit"] == "ac"
    for plan in ["digital_twin", "automation"]:
        for event in ["pricing_valid_estimate", "pricing_inquiry_success"]:
            assert page.evaluate("key => sessionStorage.getItem(key)", f"cultinex.{event}.{plan}") == "1"
    assert not errors, errors
    print("PASS", browser.browser_type.name, len(payloads), "mocked inquiries", flush=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(DATABASE_URL=f"sqlite:///{tmp}/qa.db", JWT_SECRET_KEY="local-only-qa-secret-with-at-least-32-characters",
                          RESEND_API_KEY="", SMTP_HOST="", ENVIRONMENT="development", STAGING_MODE="true")
        from app.web import app
        from app.config import settings
        settings.brain_evaluation_file = None
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        while not server.started and thread.is_alive():
            time.sleep(.05)
        try:
            origin = "http://127.0.0.1:" + str(server.servers[0].sockets[0].getsockname()[1])
            with sync_playwright() as pw:
                for name in sys.argv[2:] or ["chromium", "webkit", "firefox"]:
                    evidence = None
                    if len(sys.argv) > 1 and name == "chromium":
                        evidence = Path(sys.argv[1])
                        evidence.mkdir(parents=True, exist_ok=True)
                    browser = getattr(pw, name).launch()
                    check(browser, origin, evidence)
                    browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
