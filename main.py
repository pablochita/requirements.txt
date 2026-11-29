import os
import sys
import json
from playwright.sync_api import sync_playwright

payload = json.loads(os.environ.get("PAYLOAD", "{}"))
url = payload.get("url", "https://example.com")
title = payload.get("title", "My Test Title")
desc = payload.get("description", "This is a test description.")
tag = "bookmark"

BASE_URL = "https://www.99bookmarking.com"

print(f"Posting: {url} | {title}")


def dump_debug(page, prefix="debug"):
    try:
        print(f"Current URL: {page.url}")
        print(f"Page title: {page.title()}")
        toast = page.locator(".jq-toast-single")
        if toast.count() > 0:
            print(f"Toast message: {toast.all_inner_texts()}")
        page.screenshot(path=f"{prefix}.png", full_page=True)
        with open(f"{prefix}.html", "w", encoding="utf-8") as f:
            f.write(page.content())
        print(f"Saved {prefix}.png and {prefix}.html")
    except Exception as dbg_err:
        print(f"Could not save debug files: {dbg_err}")


def post_to_99bookmarking(page):
    # 1. LOGIN (wait for full load so form-validate.js & custom.js initialize)
    print("Logging in...")
    page.goto(f"{BASE_URL}/login", wait_until="load", timeout=45000)
    page.locator("form.login-form #username").wait_for(state="visible", timeout=20000)

    page.fill("form.login-form #username", os.environ["SITE_USER"])
    page.fill("form.login-form #password", os.environ["SITE_PASS"])

    submit_btn = page.locator('form.login-form input[name="submit"][type="submit"]')
    submit_btn.click()

    # Wait for either redirect away from /login or a toast message
    page.wait_for_timeout(4000)
    print(f"After login URL: {page.url}")

    toast = page.locator(".jq-toast-single")
    if toast.count() > 0:
        print(f"Login toast: {toast.all_inner_texts()}")

    # 2. GO TO SUBMIT PAGE
    print("Opening submit page...")
    page.goto(f"{BASE_URL}/submit", wait_until="load", timeout=45000)

    if "/login" in page.url:
        raise RuntimeError(
            f"Still redirected to {page.url}. Verify SITE_USER/SITE_PASS secrets in GitHub (note: SITE_USER must be your username, not email, unless your username is an email)."
        )

    # STEP 1: URL
    print("Step 1: Entering URL...")
    url_input = page.locator("#checkUrl")
    url_input.wait_for(state="visible", timeout=20000)
    url_input.fill(url)
    page.click(".checkUrl")

    # Wait for Step 2 to appear
    page.wait_for_selector(".submit2", state="visible", timeout=15000)

    # STEP 2: DETAILS
    print("Step 2: Entering details...")
    page.fill("#articleTitle", title)
    page.select_option("#category", index=1)
    page.fill("#tag", tag)
    page.fill("#description", desc)
    page.click(".saveChanges")

    # Wait for Step 3 to appear
    page.wait_for_selector(".submit3", state="visible", timeout=15000)

    # STEP 3: CONFIRM
    print("Step 3: Confirming...")
    page.click("#submit")

    page.wait_for_timeout(3000)
    print("✅ 99bookmarking done!")


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    try:
        post_to_99bookmarking(page)
    except Exception as e:
        print(f"❌ Failed: {e}")
        dump_debug(page)
        browser.close()
        sys.exit(1)
    browser.close()
