"""Run separately with Playwright and a locally served, built dashboard."""
import os

from playwright.sync_api import expect, sync_playwright


def smoke():
    url = os.environ.get("DRIVE_SENTINEL_TEST_URL", "http://127.0.0.1:8000")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        context = browser.new_context(viewport={"width":390,"height":844})
        page, mirror = context.new_page(), context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        for tab in (page,mirror):
            tab.goto(url)
            expect(tab.get_by_role("button",name="Start session")).to_be_enabled()
        expect(page.get_by_text("No live image available")).to_have_count(2)
        page.get_by_role("button",name="Start session").click()
        page.get_by_role("button",name="Brake: Released").click()
        expect(mirror.get_by_role("button",name="Brake: Pressed")).to_be_visible()
        page.get_by_role("button",name="Clutch: Released").click()
        expect(mirror.get_by_role("button",name="Clutch: Pressed")).to_be_visible()
        page.get_by_role("button",name="Pause",exact=True).click()
        expect(mirror.get_by_role("button",name="Resume",exact=True)).to_be_enabled()
        expect(page.get_by_role("button",name="Brake: Released")).to_be_disabled()
        page.get_by_role("button",name="Resume",exact=True).click()
        page.get_by_role("button",name="End session").click()
        page.get_by_role("button",name="Check integrity").click()
        expect(page.get_by_text("Integrity valid",exact=True)).to_be_visible()
        page.reload()
        page.get_by_role("button",name="· Ended ·",exact=False).click()
        expect(page.get_by_role("heading",name="Report:",exact=False)).to_be_visible()
        expect(page.get_by_text("Integrity valid",exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Layout overflows a phone viewport"
        assert not errors, errors
        browser.close()
    print("PASS: two tabs; two pedals; controls; report after refresh; signed integrity; 390px layout")


if __name__ == "__main__":
    smoke()
