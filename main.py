import os
import json
from playwright.sync_api import sync_playwright

# Read payload sent from GAS
payload = json.loads(os.environ.get("PAYLOAD", "{}"))
url = payload.get("url", "https://example.com")
title = payload.get("title", "My Test Title")
desc = payload.get("description", "This is a test description.")
tag = "bookmark" # Required by the site

print(f"Posting: {url} | {title}")

def post_to_99bookmarking(page):
    # 1. LOGIN
    page.goto("https://99bookmarking.com/login")
    page.fill("#username", os.environ["SITE_USER"])
    page.fill("#password", os.environ["SITE_PASS"])
    page.click("button[type='submit']") # Assuming this is the login button
    
    # 2. GO TO SUBMIT PAGE
    page.goto("https://99bookmarking.com/submit")
    
    # STEP 1: URL
    print("Step 1: Entering URL...")
    page.fill("#checkUrl", url)
    page.click(".checkUrl") # Click the Continue button
    
    # Wait for Step 2 to appear
    page.wait_for_selector(".submit2", state="visible", timeout=10000)
    
    # STEP 2: DETAILS
    print("Step 2: Entering details...")
    page.fill("#articleTitle", title)
    page.select_option("#category", index=1) # Selects the first category
    page.fill("#tag", tag)
    page.fill("#description", desc)
    page.click(".saveChanges") # Click the "Save changes and submit" button
    
    # Wait for Step 3 to appear
    page.wait_for_selector(".submit3", state="visible", timeout=10000)
    
    # STEP 3: CONFIRM
    print("Step 3: Confirming...")
    page.click("#submit") # Click the final "Submit Story" button
    
    # Wait for success (wait for navigation or a success message)
    page.wait_for_timeout(3000)
    print("✅ 99bookmarking done!")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    try:
        post_to_99bookmarking(page)
    except Exception as e:
        print(f"❌ Failed: {e}")
    browser.close()
