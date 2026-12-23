"""Real Edge end-to-end check. Writes only to the private V1.1 demo."""
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from dotenv import dotenv_values
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
src = root / ".review/v11/src"
cfg = dotenv_values(src / ".env")
if (cfg.get("DB_PORT"), cfg.get("COMPANY_PORT"), cfg.get("DB_HOST")) != ("13311", "8111", "127.0.0.1"):
    raise RuntimeError("Run from the checkout with the V1.1 demo configured")
images = root / ".review/screens"
images.mkdir(exist_ok=True)
errors = []


def fault(mode):
    subprocess.run([sys.executable, "-B", "-m", "company_lab.application_faults", mode],
                   cwd=src, check=True)


def click(name):
    page.get_by_role("button", name=name, exact=True).click()
    expect(page.locator("#workspace")).not_to_have_attribute("aria-busy", "true", timeout=30000)
    assert not page.locator(".message.error:visible").count(), page.locator(".message.error").inner_text()


def login(name):
    if page.locator("#logout").is_visible():
        click("Sign out")
    page.fill("#username", name)
    page.fill("#password", cfg["REVIEW_PASSWORD"])
    click("Sign in")
    expect(page.locator("#workspace")).to_be_visible()


def choose(label, value=None):
    field = page.get_by_role("combobox", name=label, exact=True)
    if value is None:
        field.select_option(index=1)
    else:
        field.select_option(value=value)


def mapping(name, target):
    choose("Helpdesk employee", str(target))
    choose("Application", "1")
    if page.get_by_text(f"Company Lab · {name}", exact=False).count() == 0:
        page.get_by_label("Target user ID").fill(str(target))
        click("Validate and create mapping")
        choose("Helpdesk employee", str(target))
        choose("Application", "1")
    click("Check current mapping")
    expect(page.locator("#workspace-message")).to_contain_text(f"to {name} ")


def scenario(name, resource, break_records=False):
    login(name)
    expect(page.locator("#admin-nav")).to_be_hidden()
    title = "Access denied " + resource.replace("_", " ") + " " + uuid4().hex[:5]
    choose("Affected application", "1")
    choose("Affected resource", resource)
    choose("Affected operation", "READ")
    page.get_by_label("Incident title").fill(title)
    page.get_by_label("Description and symptoms").fill("Access denied when reading " + resource)
    if break_records:
        page.screenshot(path=images / "intake.png")
    click("Submit incident")
    expect(page.get_by_text("ASSIGNED", exact=True)).to_be_visible()
    login("meera")
    page.locator(".ticket-row").filter(has_text=title).click()
    click("Start investigation")
    click("Run diagnostics")
    choose("Contract version")
    choose("Supporting diagnostic record")
    page.get_by_label("Root cause", exact=True).fill("Investigated access to " + resource)
    click("Confirm investigation")
    for expected in (["FAILED", "PASSED"] if break_records else ["PASSED"]):
        if expected == "PASSED" and break_records:
            fault("restore-function")
        page.get_by_label("What was changed?").fill("Checked assigned role and restored resource access.")
        click("Submit repair for verification")
        click("Run verification")
        report = page.locator("#verification-detail")
        expect(report.locator(".status").first).to_have_text(expected)
        expect(report).to_contain_text(resource)
        expect(report).to_contain_text(name)
        print(name, resource, expected)
        if break_records:
            report.evaluate("node => window.scrollBy(0,node.getBoundingClientRect().top-70)")
            page.screenshot(path=images / f"{expected}.png")
    login(name)
    page.locator(".ticket-row").filter(has_text=title).click()
    expect(page.get_by_role("heading", name="Incident progress")).to_be_visible()
    expect(page.get_by_text("VERIFIED RESOLVED", exact=True)).to_be_visible()
    expect(page.get_by_text("Diagnostic evidence", exact=True)).to_have_count(0)
    click("Notifications")
    expect(page.locator("#page")).to_contain_text("verified and resolved")
    page.set_viewport_size({"width": 390, "height": 844})
    click("Incident tickets")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=images / "mobile.png")
    page.set_viewport_size({"width": 1440, "height": 950})


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    print("Edge", browser.version)
    page = browser.new_page(viewport={"width": 1440, "height": 950})
    page.set_default_timeout(8000)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto("http://127.0.0.1:8110/app")
    page.screenshot(path=images / "login.png")
    login("helpdesk_admin")
    click("Administration")
    click("Manage employee identities")
    mapping("priya", 2)
    mapping("arun", 1)
    try:
        fault("break-function")
        scenario("priya", "employee_records", True)
    finally:
        fault("restore-function")
    scenario("arun", "company_notices")
    page.reload()
    expect(page.locator("#login-form")).to_be_visible()
    assert not errors, errors
    browser.close()
    print("PASS browser workflows, responsive layout and session reset")
