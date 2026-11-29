import os
import json
from playwright.sync_api import sync_playwright

# Read payload sent from GAS
payload = json.loads(os.environ.get("PAYLOAD", "{}"))
url = payload.get("url", "")
title = payload.get("title", "")
desc = payload.get("description", "")

print(f"Posting: {url} | {title}")

def post_to_site_abc(page):
    # NOTE: These selectors are examples. You must change them to match the real website's code.
    page.goto("https://www.99bookmarking.com/login")
    page.fill("#username", "YOUR_USER")
    page.fill("#password", "YOUR_PASS")
    page.click("#login-btn")
    page.goto("https://www.99bookmarking.com/submit")
    page.fill("#url", url)
    page.fill("#title", title)
    page.fill("#description", desc)
    page.click("#submit-btn")
    print("✅ 99bookmarking done")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    try:
        post_to_site_abc(page)
    except Exception as e:
        print(f"❌ Failed: {e}")
    browser.close()
