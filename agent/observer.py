import asyncio
from playwright.async_api import async_playwright, Page
from bs4 import BeautifulSoup
import os

AUTH_FILE = "storage/asana_auth_state.json"
SCREENSHOT_PATH = "storage/screenshots/asana_page.png"
DOM_PATH = "storage/dom/asana_page.html"


async def scrape_page(url: str):
    """
    Loads an authenticated session, navigates to a URL,
    and scrapes its screenshot and DOM.
    """
    if not os.path.exists(AUTH_FILE):
        print(f"❌ Error: Auth file not found at {AUTH_FILE}")
        print("Please run 'python setup_auth.py' first.")
        return None, None

    print(f"🚀 Launching browser...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)  # Run headless now

        context = await browser.new_context(storage_state=AUTH_FILE)
        page = await context.new_page()

        print(f"Navigating to {url}...")
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
        except Exception as e:
            print(f"⚠️ Warning: Navigation timed out, but proceeding anyway. {e}")

        await page.wait_for_timeout(8000)

        print(f"📸 Taking screenshot...")
        await page.screenshot(path=SCREENSHOT_PATH, full_page=True)

        print(f"📄 Scraping and minifying DOM...")
        html_content = await page.content()

        soup = BeautifulSoup(html_content, 'html.parser')

        for s in soup(['script', 'style', 'link']):
            s.decompose()

        body = soup.find('body')
        if body:
            clean_html = str(body)
        else:
            clean_html = str(soup)

        with open(DOM_PATH, "w", encoding="utf-8") as f:
            f.write(clean_html)

        await browser.close()

        print("✅ Observation complete.")
        print(f"   -> Screenshot saved to {SCREENSHOT_PATH}")
        print(f"   -> MINIFIED DOM saved to {DOM_PATH}")

        return SCREENSHOT_PATH, DOM_PATH


if __name__ == "__main__":
    # --- IMPORTANT ---
    # 1. Log in to Asana (using setup_auth.py)
    # 2. Go to the "Projects" page or a specific Kanban board.
    # 3. Copy that URL and paste it here.

    # Example URL (replace this with your own):
    TARGET_URL = "YOUR_ASANA_PROJECT_URL_HERE"

    if TARGET_URL == "YOUR_ASANA_PROJECT_URL_HERE":
        print("=" * 50)
        print("❌ ERROR: Please update the 'TARGET_URL' in agent/observer.py")
        print("=" * 50)
    else:
        asyncio.run(scrape_page(TARGET_URL))