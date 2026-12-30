"""Run from backend with python -m scripts.check_website and Playwright installed."""
import os
import tempfile
import threading
import time

import pyotp
import uvicorn
from playwright.sync_api import sync_playwright


def check(browser, origin, mailbox, width):
    page = browser.new_page(viewport={"width": width, "height": 820})
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    for path in ["/app/farmer.html", "/app/access.html",
                 "/app/workspace.html", "/app/signup.html", "/app/about.html", "/"]:
        page.goto(origin + path)
        page.wait_for_selector(".preferences")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
        assert not page.evaluate("""Array.from(document.querySelectorAll('a[href^="#"]'))
            .filter(a => a.hash && !document.getElementById(a.hash.slice(1))).map(a => a.hash)"""), path
        if path == "/app/about.html":
            assert page.locator(".team-list li p").count() == 6
        if path == "/app/farmer.html":
            page.click(".field-map button:first-child")
            assert "Zone A" in page.inner_text("#reading")
        if path == "/app/access.html":
            page.wait_for_selector("#request")
            assert not page.locator("#request select, #again").count()
            assert page.locator("#request [name=purpose]").input_value() == "reset"
    if width < 500:
        page.click(".menu-toggle")
        page.click('.main-nav a[href="#pricing"]')
    page.click(".preferences")
    for language in ["te", "hi", "en"]:
        page.select_option("[name=language]", language)
        assert page.get_attribute("html", "lang") == language
    page.select_option("[name=theme]", "dark")
    page.click("dialog button")
    page.wait_for_function("document.querySelector('#monthly').textContent.includes('1,000')")
    page.fill("#quote [name=area]", "0.5")
    assert page.inner_text("#monthly") == "₹50.00"
    assert "Total ₹150.00" in page.inner_text("#savings")
    page.fill("#quote [name=area]", "10")
    page.check("[value=automation]")
    page.click("#quote summary")
    page.check("[value=Rice]")
    assert "2,500" in page.inner_text("#monthly")
    email = f"farmer{width}@example.org"
    password = "BrowserExample123"

    def submit(selector, **fields):
        for key, value in fields.items():
            page.fill(f"{selector} [name={key}]", value)
        page.click(selector + " .button-primary")

    submit("#quote", full_name="Farm Owner", email=email)
    page.get_by_text("saved. Thank you", exact=False).wait_for()
    page.click(".hero-actions .button-primary")
    submit("#signup", username=f"Grower_{width}", full_name="Farm Owner", email=email, password=password, confirm=password)
    page.wait_for_selector("#email-code")
    assert mailbox[-1][:2] == (email, "otp")
    assert page.input_value("#email-code [name=email]") == email
    assert page.url.endswith("/app/signup.html")
    old_code = mailbox[-1][2]
    page.click("#resend-code")
    page.wait_for_function("document.querySelector('#feedback').textContent.includes('new code')")
    assert mailbox[-1][2] != old_code
    wrong = f"{(int(mailbox[-1][2]) + 1) % 1_000_000:06d}"
    submit("#email-code", code=wrong, password=password)
    page.wait_for_selector("#feedback.error")
    assert page.locator("#continue").is_hidden()
    submit("#email-code", code=mailbox[-1][2], password=password)
    page.click("#continue")
    submit("#login", email=email, password=password)
    page.wait_for_selector("#welcome")
    assert page.inner_text("#person") == f"Grower_{width}"
    page.click("#logout")
    page.click('#help a[href="access.html"]')
    submit("#request", email=email)
    page.wait_for_selector("#continue")
    assert mailbox[-1][:2] == (email, "reset")
    page.goto(origin + "/app/access.html#reset=" + mailbox[-1][2])
    changed = "ChangedExample456"
    submit("#complete", password=changed, confirm=changed)
    page.click("#continue")
    submit("#login", email=f"admin{width}@example.org", password=password)
    page.click("#setup")
    page.wait_for_selector("#secret")
    totp = pyotp.TOTP(page.inner_text("#secret"))
    submit("#verify", code=totp.now())
    page.click("#saved")
    page.click("#mfa summary")
    submit("#login", email=f"admin{width}@example.org", password=password, otp=totp.now())
    page.wait_for_selector("#manage")
    assert page.locator("#inbox").count() == 0
    page.click("#parcel-panel summary")
    page.select_option("#parcel-form [name=district]", "Prakasam")
    page.wait_for_function("Array.from(document.querySelector('[name=mandal]').options).some(o => o.value === 'Tangutur')")
    page.select_option("#parcel-form [name=mandal]", "Tangutur")
    page.select_option("#parcel-form [name=village]", "Konijedu")
    assert page.locator("#parcel-form [name=land_use]").count() == 0
    page.select_option("#parcel-form [name=district]", "Guntur")
    assert page.input_value("#parcel-form [name=village]") == ""
    page.select_option("#parcel-form [name=district]", "Prakasam")
    page.select_option("#parcel-form [name=mandal]", "Tangutur")
    page.select_option("#parcel-form [name=village]", "Konijedu")
    page.select_option("#parcel-farmer", label="Farm Owner · " + email)
    page.fill("#parcel-form [name=farm_name]", f"Farm {width}")
    page.route("**/static/data/ap-survey-tiles.json", lambda route: route.fulfill(json=[]))
    page.route("**/parcels/regional-lookup?**", lambda route: route.fulfill(json={"features": []}))
    page.fill("#parcel-form [name=survey]", "101")
    page.wait_for_function("document.querySelector('#parcel-result').textContent.includes('No regional match')")
    page.fill("#parcel-form [name=latitude]", "15.4")
    page.fill("#parcel-form [name=longitude]", "80.0")
    page.locator("#parcel-form [name=longitude]").blur()
    page.check("#parcel-form [name=confirmed]")
    page.click("#parcel-form button[type=submit], #parcel-form .button-primary")
    page.locator("#farms .assigned").filter(has_text="Farm Owner").first.wait_for()
    page.click("#logout")
    submit("#login", email=email, password=changed)
    page.wait_for_selector("#farms article")
    assert page.locator("#farms article").count() == 1
    assert not page.is_visible("#manage")
    assert not page.locator('#staff-tools a').count()
    page.get_by_role("button", name="Edit", exact=True).click()
    page.fill("#farms [name=crop]", "Rice")
    page.get_by_role("button", name="Save crop").click()
    page.wait_for_function("document.querySelector('#status').textContent.includes('Crop saved')")
    assert page.locator("#parcel-panel").is_hidden()
    page.click(".preferences")
    page.click('dialog a[href="/app/profile.html"]')
    assert page.locator("#profile [name=username]").evaluate("x => x.readOnly")
    page.click("#edit-profile")
    page.fill("#profile [name=username]", "TrialHandle")
    page.click("#cancel-profile")
    assert page.input_value("#profile [name=username]") == f"Grower_{width}"
    page.goto(origin + "/#pricing")
    page.wait_for_function("document.querySelector('#quote [name=email]').disabled")
    assert page.locator("#quote [name=full_name]").is_hidden()
    page.click("#quote .button-primary")
    page.get_by_text("saved. Thank you", exact=False).wait_for()
    page.goto(origin + "/app/workspace.html")
    page.click("#subscription summary")
    page.select_option("#plan select", "digital_twin")
    page.click("#plan button")
    page.wait_for_function("document.querySelector('#status').textContent.includes('Preference saved')")
    page.context.clear_cookies(name="tt_access")
    page.reload()
    page.wait_for_selector("#farms article")
    assert "Farm " + str(width) in page.inner_text("#farms")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#logout")
    page.wait_for_selector("#login")
    submit("#login", email=f"dev{width}@example.org", password=password)
    page.click("#setup")
    page.wait_for_selector("#secret")
    dev_otp = pyotp.TOTP(page.inner_text("#secret"))
    submit("#verify", code=dev_otp.now())
    page.click("#saved")
    page.click("#mfa summary")
    submit("#login", email=f"dev{width}@example.org", password=password, otp=dev_otp.now())
    page.click('#staff-tools a[href="workspace.html?admin"]')
    page.wait_for_selector("#manage")
    page.click("#back-profile")
    page.click('main a[href="workspace.html"]')
    page.click('#staff-tools a[href="/developer"]')
    page.wait_for_function("document.querySelector('#staff-picker').options.length > 1")
    page.wait_for_selector("#policy")
    page.wait_for_selector("#farm-tools")
    page.fill("#policy [name=model_version]", "browser-test")
    page.click("#policy button")
    submit("#proof", password=password)
    page.wait_for_function("document.querySelector('#status').textContent.includes('Changes saved')")
    page.wait_for_function("document.querySelector('#audit').textContent.includes('developer.controls')")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#logout")
    page.wait_for_selector("#login")
    assert not errors, errors
    page.close()
    print(browser.version, width, "passed")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(DATABASE_URL=f"sqlite:///{tmp}/check.db", ENVIRONMENT="development",
                          COOKIE_SECURE="false", COOKIE_DOMAIN="", MAIL_TEST_RECIPIENT="", RESEND_API_KEY="", SMTP_HOST="",
                          FIREBASE_GOOGLE_ENABLED="false", FIREBASE_PHONE_ENABLED="false",
                          JWT_SECRET_KEY="test-only-website-check-local-credentials")
        from app.web import app
        from app.config import settings
        from app.database import Base, engine, SessionLocal
        from app.routers import accounts
        from app.models import User
        from app.security import hash_password

        if engine.url.database != f"{tmp}/check.db":
            raise RuntimeError("Unexpected test database")
        settings.brain_plan_dir = settings.brain_evaluation_file = None
        settings.smtp_host = "capture.invalid"
        mailbox = []
        accounts.deliver = lambda *args: mailbox.append(args)
        Base.metadata.create_all(engine)
        with SessionLocal() as db:
            for size in [390, 1366]:
                dev_email = f"dev{size}@example.org"
                db.add(User(email=dev_email, role="developer", developer_grants=3, full_name="Developer",
                            password_hash=hash_password("BrowserExample123")))
                db.add(User(email=f"admin{size}@example.org", role="admin", full_name="Admin",
                            password_hash=hash_password("BrowserExample123")))
            db.commit()
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        try:
            origin = "http://127.0.0.1:" + str(server.servers[0].sockets[0].getsockname()[1])
            with sync_playwright() as pw:
                check(pw.chromium.launch(channel="chrome"), origin, mailbox, 390)
                check(pw.firefox.launch(), origin, mailbox, 1366)
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            engine.dispose()


if __name__ == "__main__":
    main()
