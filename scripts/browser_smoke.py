"""Optional Playwright browser check against a running local server; no mocked model."""
import json
import os
import time
from pathlib import Path
from playwright.sync_api import sync_playwright


def main():
    root = Path(__file__).resolve().parents[1]
    credentials = json.loads((root / ".runtime/browser-login.json").read_text())
    output = root / "reports/screenshots"
    output.mkdir(exist_ok=True, parents=True)
    url = os.environ.get("STATUTE_BROWSER_URL", "http://127.0.0.1:8002")
    checks = []
    with sync_playwright() as pw:
        executables = list((Path(os.environ["LOCALAPPDATA"]) / "ms-playwright").glob("chromium-*/chrome-win/chrome.exe"))
        browser = pw.chromium.launch(executable_path=str(executables[-1]) if executables else None)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url + "/login")
        page.screenshot(path=str(output / "login.png"), full_page=True)
        page.locator("#username").fill(credentials["username"])
        page.locator("#password").fill(credentials["password"])
        page.get_by_role("button", name="Sign in", exact=True).click()
        page.wait_for_url(url + "/")
        page.screenshot(path=str(output / "research.png"), full_page=True)
        checks.append("Signed in with real session and CSRF flow")
        page.goto(url + "/threads")
        page.locator("#name").fill("Source verification matter")
        page.get_by_role("button", name="Create thread").click()
        tid = page.url.rsplit("/", 1)[1]
        page.goto(url + "/library")
        page.screenshot(path=str(output / "library.png"), full_page=True)
        page.goto(url + "/library/DPDP%20Act/12")
        page.get_by_role("button", name="Pin section", exact=True).click()
        assert page.get_by_role("link", name="DPDP Act 12", exact=False).count() >= 1
        checks.append("Browsed real corpus and pinned DPDP section 12")
        page.goto(url + f"/threads/{tid}/note")
        assert "Right to correction and erasure" in page.content()
        page.screenshot(path=str(output / "note.png"), full_page=True)
        page.pdf(path=str(output / "research-note.pdf"), format="A4", print_background=True)
        checks.append("Printed research note with exact pinned text")
        page.goto(url + "/library?q=security")
        assert page.get_by_role("heading", name="Search results").count() == 1
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(url + "/library")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.screenshot(path=str(output / "library-mobile.png"), full_page=True)
        checks.append("Keyword search and mobile layout checked")
        page.set_viewport_size({"width": 1440, "height": 1000})
        page.goto(url + "/")
        page.locator("#question").fill("How do you bake a sourdough bread starter at home?")
        page.get_by_role("button", name="Search & Answer").click(timeout=300000)
        page.get_by_text("Not found in the loaded Acts", exact=True).wait_for(timeout=300000)
        page.screenshot(path=str(output / "refusal.png"), full_page=True)
        page.get_by_role("button", name="Save answer", exact=True).click()
        assert "Not found in the loaded Acts" in page.content()
        checks.append("Real BGE retrieval refused calibration bread question and saved refusal to a thread")
        assert not errors, errors
        browser.close()
    (root / "reports/browser-smoke.json").write_text(json.dumps({"checks": checks, "javascript_errors": errors}, indent=2))
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
