import os
import sys
import json
import time
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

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
    {"name": "social-bookmarkingsites", "base_url": "https://www.social-bookmarkingsites.com"},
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


def first_visible(page, selectors, timeout=12000):
    deadline = time.time() + (timeout / 1000.0)
    while time.time() < deadline:
        for sel in selectors:
            loc = page.locator(sel)
            try:
                count = loc.count()
                for i in range(count):
                    item = loc.nth(i)
                    if item.is_visible():
                        return item
            except Exception:
                pass
        time.sleep(0.25)
    raise PlaywrightTimeoutError(f"None of selectors became visible within {timeout}ms: {selectors}")


def dump_debug(page, prefix="debug"):
    try:
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in prefix)
        print(f"[{safe}] Current URL: {page.url}")
        print(f"[{safe}] Page title: {page.title()}")
        toast = page.locator(".jq-toast-single, .toast, .alert, .alert-danger, .alert-warning, .alert-success")
        if toast.count() > 0:
            texts = [t.strip() for t in toast.all_inner_texts() if t and t.strip()]
            if texts:
                print(f"[{safe}] Notices/Toasts: {texts}")
        page.screenshot(path=f"{safe}.png", full_page=True)
        with open(f"{safe}.html", "w", encoding="utf-8") as f:
            f.write(page.content())
        print(f"[{safe}] Saved {safe}.png and {safe}.html")
    except Exception as dbg_err:
        print(f"Could not save debug files for {prefix}: {dbg_err}")


def login_to_site(page, site, site_user, site_pass):
    base_url = site["base_url"].rstrip("/")
    name = site["name"]
    print(f"[{name}] Logging in...")

    page.goto(f"{base_url}/login", wait_until="domcontentloaded", timeout=35000)
    page.wait_for_timeout(1000)

    title_text = (page.title() or "").strip().lower()
    if "security verification" in title_text:
        raise RuntimeError("Blocked by Security Verification challenge on login page.")

    user_field = first_visible(
        page,
        [
            "form.login-form #username",
            "#username",
            'input[name="username"]',
            'input[name="email"]',
            'input[type="email"]',
        ],
        timeout=15000,
    )
    pass_field = first_visible(
        page,
        [
            "form.login-form #password",
            "#password",
            'input[name="password"]',
            'input[type="password"]',
        ],
        timeout=15000,
    )

    user_field.fill(site_user)
    pass_field.fill(site_pass)
    pass_field.press("Enter")

    page.wait_for_timeout(3500)
    if "/login" in page.url.lower():
        try:
            submit_btn = first_visible(
                page,
                [
                    'form.login-form input[name="submit"][type="submit"]',
                    'form.login-form button[type="submit"]',
                    'button[type="submit"]',
                    'input[type="submit"]',
                ],
                timeout=3000,
            )
            submit_btn.click()
            page.wait_for_timeout(3000)
        except Exception:
            pass

    print(f"[{name}] After login URL: {page.url}")

    if "/login" in page.url.lower():
        toast = page.locator(".jq-toast-single, .alert-danger")
        detail = ""
        if toast.count() > 0:
            detail = f" | Notices: {[t.strip() for t in toast.all_inner_texts() if t and t.strip()]}"
        raise RuntimeError(f"Still on login page ({page.url}) after login attempt{detail}.")


def submit_bookmark_on_site(page, site, item):
    base_url = site["base_url"].rstrip("/")
    name = site["name"]

    page.goto(f"{base_url}/submit", wait_until="domcontentloaded", timeout=35000)
    if "/login" in page.url.lower():
        raise RuntimeError(f"Redirected to login ({page.url}) when opening /submit.")

    # Step 1: URL
    url_input = first_visible(
        page,
        ["#checkUrl", 'input[name="url"]', 'input[type="url"]'],
        timeout=15000,
    )
    url_input.fill(item["url"])

    check_btn = first_visible(
        page,
        [".checkUrl", 'button:has-text("Check")', 'button:has-text("Next")', 'button[type="submit"]'],
        timeout=10000,
    )
    check_btn.click()

    # Step 2: Details
    first_visible(
        page,
        [".submit2", "#articleTitle", 'input[name="title"]'],
        timeout=15000,
    )

    title_input = first_visible(page, ["#articleTitle", 'input[name="title"]'], timeout=10000)
    title_input.fill(item["title"])

    cat_loc = page.locator("#category, select[name='category']").first
    if cat_loc.count() > 0:
        try:
            options = cat_loc.locator("option")
            if options.count() > 1:
                val = options.nth(1).get_attribute("value")
                if val is not None:
                    cat_loc.select_option(value=val)
                else:
                    cat_loc.select_option(index=1)
        except Exception:
            pass

    tag_loc = page.locator("#tag, input[name='tag'], input[name='tags']").first
    if tag_loc.count() > 0 and tag_loc.is_visible():
        tag_loc.fill(item["tag"])

    desc_loc = first_visible(
        page,
        ["#description", 'textarea[name="description"]', 'input[name="description"]'],
        timeout=10000,
    )
    desc_loc.fill(item["description"])

    save_btn = first_visible(
        page,
        [".saveChanges", 'button:has-text("Save")', 'button:has-text("Next")', 'button[type="submit"]'],
        timeout=10000,
    )
    save_btn.click()

    # Step 3: Confirm
    first_visible(
        page,
        [".submit3", "#submit", 'button:has-text("Submit")', 'button:has-text("Confirm")'],
        timeout=15000,
    )

    confirm_btn = first_visible(
        page,
        ["#submit", '.submit3 button[type="submit"]', 'button:has-text("Submit")', 'button:has-text("Confirm")'],
        timeout=10000,
    )
    confirm_btn.click()
    page.wait_for_timeout(3000)

    notices = []
    for loc_sel in [".jq-toast-single", ".alert-danger", ".alert-warning", ".alert-success", ".toast"]:
        loc = page.locator(loc_sel)
        if loc.count() > 0:
            notices.extend([t.strip() for t in loc.all_inner_texts() if t and t.strip()])

    joined_notices = " ".join(notices).lower()
    real_errors = ["already exists", "duplicate", "invalid login", "invalid url", "failed to submit"]
    if any(err_word in joined_notices for err_word in real_errors):
        raise RuntimeError(f"Site reported an error: {' | '.join(notices)}")

    if notices:
        print(f"[{name}] Notices: {' | '.join(notices)}")
    print(f"[{name}] Post-submit URL: {page.url}")


def run_all():
    site_user = os.environ["SITE_USER"].strip()
    site_pass = os.environ["SITE_PASS"].strip()
    proxy_server = os.environ.get("PROXY_SERVER", "").strip()
    bookmarks = extract_bookmarks(payload)

    requested_sites = payload.get("sites") if isinstance(payload, dict) else None
    if isinstance(requested_sites, list) and requested_sites:
        allowed = {str(s).strip().lower() for s in requested_sites}
        active_targets = [s for s in TARGETS if s["name"].lower() in allowed]
    else:
        active_targets = TARGETS

    results = []
    launch_kwargs = {"headless": True}
    if proxy_server:
        launch_kwargs["proxy"] = {"server": proxy_server}
        print(f"Using proxy: {proxy_server}")

    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kwargs)
        for site in active_targets:
            context = browser.new_context(viewport={"width": 1366, "height": 900})
            page = context.new_page()
            try:
                login_to_site(page, site, site_user, site_pass)
                for b_idx, item in enumerate(bookmarks, start=1):
                    print(f"[{site['name']}] ({b_idx}/{len(bookmarks)}) Posting {item['url']} | {item['title']} | {item['description']}")
                    submit_bookmark_on_site(page, site, item)
                    print(f"[{site['name']}] ({b_idx}/{len(bookmarks)}) Done.")
                    if b_idx < len(bookmarks):
                        time.sleep(3)
                results.append((site["name"], "OK", f"{len(bookmarks)} item(s)"))
            except Exception as err:
                print(f"[{site['name']}] ❌ Error: {err}")
                dump_debug(page, prefix=f"debug_{site['name']}")
                results.append((site["name"], "FAIL", str(err)))
            finally:
                context.close()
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
