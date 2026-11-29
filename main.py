import os
import sys
import json
import time
from playwright.sync_api import sync_playwright

payload = json.loads(os.environ.get("PAYLOAD", "{}"))
DEFAULT_TAG = "bookmark"

TARGETS = [
    {"name": "99bookmarking", "base_url": "https://www.99bookmarking.com"},
    {"name": "bookmarkslist", "base_url": "https://bookmarkslist.com"},
    {"name": "expertbookmarking", "base_url": "https://www.expertbookmarking.com"},
    {"name": "freewebmarks", "base_url": "https://www.freewebmarks.com"},
    {"name": "pbookmarking", "base_url": "https://www.pbookmarking.com"},
    {"name": "sbookmarking", "base_url": "https://www.sbookmarking.com"},
    {"name": "abookmarking", "base_url": "https://www.abookmarking.com"},
    {"name": "freebookmarkingsite", "base_url": "https://www.freebookmarkingsite.com"},
    {"name": "letsdobookmark", "base_url": "https://www.letsdobookmark.com"},
    {"name": "realbookmarking", "base_url": "https://www.realbookmarking.com"},
    {"name": "newsocialbookmarkingsite", "base_url": "https://www.newsocialbookmarkingsite.com"},
    {"name": "bookmarkingfree", "base_url": "https://www.bookmarkingfree.com"},
    {"name": "mbookmarking", "base_url": "https://www.mbookmarking.com"},
    {"name": "ubookmarking", "base_url": "https://www.ubookmarking.com"},
    {"name": "ybookmarking", "base_url": "https://www.ybookmarking.com"},
    {"name": "fastbookmarkings", "base_url": "https://www.fastbookmarkings.com"},
]


def extract_bookmarks(raw_payload):
    if isinstance(raw_payload, dict) and isinstance(raw_payload.get("bookmarks"), list):
        items = raw_payload["bookmarks"]
    elif isinstance(raw_payload, list):
        items = raw_payload
    elif isinstance(raw_payload, dict) and raw_payload.get("url"):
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
        normalized.append({
            "url": url,
            "title": (item.get("title") or f"Bookmark {idx}").strip(),
            "description": (item.get("description") or f"Bookmark {idx} description").strip(),
            "tag": (item.get("tag") or DEFAULT_TAG).strip(),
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
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in prefix)
        print(f"[{safe}] Current URL: {page.url}")
        toast = page.locator(".jq-toast-single")
        if toast.count() > 0:
            print(f"[{safe}] Toast message: {toast.all_inner_texts()}")
        page.screenshot(path=f"{safe}.png", full_page=True)
        with open(f"{safe}.html", "w", encoding="utf-8") as f:
            f.write(page.content())
        print(f"[{safe}] Saved {safe}.png and {safe}.html")
    except Exception as dbg_err:
        print(f"Could not save debug files for {prefix}: {dbg_err}")


def login_to_site(page, site, site_user, site_pass):
    base_url = site["base_url"].rstrip("/")
    print(f"[{site['name']}] Logging in...")
    page.goto(f"{base_url}/login", wait_until="load", timeout=35000)
    page.locator("form.login-form #username").wait_for(state="visible", timeout=15000)

    page.fill("form.login-form #username", site_user)
    page.fill("form.login-form #password", site_pass)
    page.locator('form.login-form input[name="submit"][type="submit"]').click()

    page.wait_for_timeout(3500)
    print(f"[{site['name']}] After login URL: {page.url}")

    if "/login" in page.url:
        raise RuntimeError(f"Still on login page ({page.url}) after login attempt.")


def submit_bookmark_on_site(page, site, item):
    base_url = site["base_url"].rstrip("/")
    name = site["name"]

    page.goto(f"{base_url}/submit", wait_until="load", timeout=35000)
    if "/login" in page.url:
        raise RuntimeError(f"Redirected to login ({page.url}) when opening /submit.")

    # Step 1: URL
    url_input = page.locator("#checkUrl")
    url_input.wait_for(state="visible", timeout=15000)
    url_input.fill(item["url"])
    page.click(".checkUrl")

    # Step 2: Details
    page.wait_for_selector(".submit2", state="visible", timeout=12000)
    page.fill("#articleTitle", item["title"])
    if page.locator("#category").count() > 0:
        page.select_option("#category", index=1)
    if page.locator("#tag").count() > 0:
        page.fill("#tag", item["tag"])
    page.fill("#description", item["description"])
    page.click(".saveChanges")

    # Step 3: Confirm
    page.wait_for_selector(".submit3", state="visible", timeout=12000)
    page.click("#submit")
    page.wait_for_timeout(2500)


def run_all():
    site_user = os.environ["SITE_USER"].strip()
    site_pass = os.environ["SITE_PASS"].strip()
    bookmarks = extract_bookmarks(payload)

    # Optional: allow client_payload.sites = ["99bookmarking", "letsdobookmark"]
    requested_sites = payload.get("sites") if isinstance(payload, dict) else None
    if isinstance(requested_sites, list) and requested_sites:
        allowed = {str(s).strip().lower() for s in requested_sites}
        active_targets = [s for s in TARGETS if s["name"].lower() in allowed]
    else:
        active_targets = TARGETS

    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for site in active_targets:
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            try:
                login_to_site(page, site, site_user, site_pass)
                for b_idx, item in enumerate(bookmarks, start=1):
                    print(f"[{site['name']}] ({b_idx}/{len(bookmarks)}) Posting {item['url']} | {item['title']}")
                    submit_bookmark_on_site(page, site, item)
                    print(f"[{site['name']}] ({b_idx}/{len(bookmarks)}) Done.")
                    if b_idx < len(bookmarks):
                        time.sleep(2)
                results.append((site["name"], "OK", f"{len(bookmarks)} item(s)"))
            except Exception as err:
                print(f"[{site['name']}] ❌ Error: {err}")
                dump_debug(page, prefix=f"debug_{site['name']}")
                results.append((site["name"], "FAIL", str(err)))
            finally:
                page.close()
        browser.close()

    print("\n=== SUMMARY ===")
    failures = 0
    for name, status, detail in results:
        print(f"- {name}: {status} ({detail})")
        if status != "OK":
            failures += 1

    if failures == len(active_targets):
        sys.exit(1)


if __name__ == "__main__":
    run_all()
