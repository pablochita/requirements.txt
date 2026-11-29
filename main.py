import os
import sys
import json
import time
from playwright.sync_api import sync_playwright

payload = json.loads(os.environ.get("PAYLOAD", "{}"))
BASE_URL = "https://www.99bookmarking.com"
DEFAULT_TAG = "bookmark"


def extract_bookmarks(raw_payload):
    if isinstance(raw_payload, dict) and isinstance(raw_payload.get("bookmarks"), list):
        items = raw_payload["bookmarks"]
    elif isinstance(raw_payload, list):
        items = raw_payload
    elif isinstance(raw_payload, dict) and raw_payload:
        items = [raw_payload]
    else:
        items = []

    normalized = []
    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            continue
        url = (item.get("url") or "").strip()
        if not url:
            continue
        title = (item.get("title") or f"Bookmark {idx}").strip()
        desc = (item.get("description") or f"Bookmark {idx} description").strip()
        tag = (item.get("tag") or DEFAULT_TAG).strip()
        normalized.append({
            "url": url,
            "title": title,
            "description": desc,
            "tag": tag,
        })

    if not normalized:
        normalized.append({
            "url": "https://example.com",
            "title": "My Test Title",
            "description": "This is a test description.",
            "tag": DEFAULT_TAG,
        })

    return normalized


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


def login_to_99bookmarking(page):
    site_user = os.environ["SITE_USER"].strip()
    site_pass = os.environ["SITE_PASS"].strip()

    print("Logging in...")
    page.goto(f"{BASE_URL}/login", wait_until="load", timeout=45000)
    page.locator("form.login-form #username").wait_for(state="visible", timeout=20000)

    page.fill("form.login-form #username", site_user)
    page.fill("form.login-form #password", site_pass)

    submit_btn = page.locator('form.login-form input[name="submit"][type="submit"]')
    submit_btn.click()

    page.wait_for_timeout(4000)
    print(f"After login URL: {page.url}")

    toast = page.locator(".jq-toast-single")
    if toast.count() > 0:
        print(f"Login toast: {toast.all_inner_texts()}")

    if "/login" in page.url:
        raise RuntimeError(
            f"Redirected to {page.url} after login. Check SITE_USER/SITE_PASS secrets or inspect debug.png."
        )


def submit_single_bookmark(page, item, index, total):
    url = item["url"]
    title = item["title"]
    desc = item["description"]
    tag = item["tag"]

    print(f"[{index}/{total}] Posting: {url} | Title: {title} | Desc: {desc}")

    print(f"[{index}/{total}] Opening submit page...")
    page.goto(f"{BASE_URL}/submit", wait_until="load", timeout=45000)

    if "/login" in page.url:
        raise RuntimeError(f"Session expired or redirected to {page.url} on submit page.")

    # STEP 1: URL
    print(f"[{index}/{total}] Step 1: Entering URL...")
    url_input = page.locator("#checkUrl")
    url_input.wait_for(state="visible", timeout=20000)
    url_input.fill(url)
    page.click(".checkUrl")

    # Wait for Step 2 to appear
    page.wait_for_selector(".submit2", state="visible", timeout=15000)

    # STEP 2: DETAILS
    print(f"[{index}/{total}] Step 2: Entering details...")
    page.fill("#articleTitle", title)
    page.select_option("#category", index=1)
    page.fill("#tag", tag)
    page.fill("#description", desc)
    page.click(".saveChanges")

    # Wait for Step 3 to appear
    page.wait_for_selector(".submit3", state="visible", timeout=15000)

    # STEP 3: CONFIRM
    print(f"[{index}/{total}] Step 3: Confirming...")
    page.click("#submit")

    page.wait_for_timeout(3000)
    toast = page.locator(".jq-toast-single")
    if toast.count() > 0:
        print(f"[{index}/{total}] Submit toast: {toast.all_inner_texts()}")
    print(f"[{index}/{total}] ✅ 99bookmarking done!")


def run_pipeline(page):
    bookmarks = extract_bookmarks(payload)
    total = len(bookmarks)
    print(f"Total bookmarks in batch: {total}")

    login_to_99bookmarking(page)

    for idx, item in enumerate(bookmarks, start=1):
        submit_single_bookmark(page, item, idx, total)
        if idx < total:
            time.sleep(3)


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    try:
        run_pipeline(page)
    except Exception as e:
        print(f"❌ Failed: {e}")
        dump_debug(page)
        browser.close()
        sys.exit(1)
    browser.close()
