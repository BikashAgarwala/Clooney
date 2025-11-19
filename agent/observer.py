from playwright.async_api import async_playwright
from bs4 import BeautifulSoup, Comment
import os
import json
import re

AUTH_FILE = "storage/asana_auth_state.json"
STORAGE_DIR = "storage"
SCREENSHOT_BEFORE_PATH = os.path.join(STORAGE_DIR, "screenshots", "state_A_before.png")
DOM_BEFORE_PATH = os.path.join(STORAGE_DIR, "dom", "state_A_before.html")
SCREENSHOT_AFTER_PATH = os.path.join(STORAGE_DIR, "screenshots", "state_B_after.png")
DOM_AFTER_PATH = os.path.join(STORAGE_DIR, "dom", "state_B_after.html")
INTERACTION_LOG_PATH = os.path.join(STORAGE_DIR, "interaction_log.json")


def minify_dom(html_content: str) -> str:
    """Minifies DOM, keeping necessary structural hints."""
    soup = BeautifulSoup(html_content, 'html.parser')

    # 1. Remove scripts/styles
    for tag in soup(['script', 'style', 'noscript', 'iframe', 'object', 'embed', 'video', 'audio']):
        tag.decompose()

    # 2. Handle SVGs: Don't delete them, just empty them to save space
    for svg in soup.find_all('svg'):
        svg.clear()
        svg.attrs = {'data-type': 'icon', 'width': '16', 'height': '16'}

    # 3. Remove Comments
    for element in soup(text=lambda text: isinstance(text, Comment)):
        element.extract()

    # 4. Attribute Stripping (Safe List)
    allowed_attrs = [
        'id', 'class', 'role', 'type', 'name',
        'aria-label', 'placeholder', 'value', 'disabled', 'href', 'src'
    ]
    for tag in soup.find_all(True):
        attrs = dict(tag.attrs)
        for attr in attrs:
            if attr not in allowed_attrs and not attr.startswith('data-'):
                del tag.attrs[attr]
        if 'class' in tag.attrs and not tag['class']:
            del tag.attrs['class']

    clean_html = str(soup)
    clean_html = re.sub(r'\s+', ' ', clean_html).strip()
    return clean_html


async def scrape_page_interactive(url: str):
    os.makedirs(os.path.join(STORAGE_DIR, "screenshots"), exist_ok=True)
    os.makedirs(os.path.join(STORAGE_DIR, "dom"), exist_ok=True)

    if not os.path.exists(AUTH_FILE):
        print(f"❌ Error: Auth file not found at {AUTH_FILE}")
        return False

    print(f"🚀 Launching browser...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(storage_state=AUTH_FILE)
        page = await context.new_page()

        print(f"Navigating to {url}...")
        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
        except Exception:
            pass

        await page.wait_for_timeout(4000)

        # --- STATE A ---
        print("📸 Capturing 'State A'...")
        await page.screenshot(path=SCREENSHOT_BEFORE_PATH, full_page=True)
        with open(DOM_BEFORE_PATH, "w", encoding="utf-8") as f:
            f.write(minify_dom(await page.content()))

        # --- INTERACTION ---
        print("🕵️  Finding trigger...")
        selector_list = [
            '[role="button"][name="Add task"]',
            'button[aria-label="Add task"]',
            'button:has-text("Add")',
            'button:has-text("New")',
            'button:has-text("Create")'
        ]

        trigger_html = ""
        for selector in selector_list:
            el = page.locator(selector).first
            if await el.is_visible():
                trigger_html = await el.evaluate("(el) => el.outerHTML")
                await el.click()
                print("   -> Clicked trigger.")
                break

        await page.wait_for_timeout(2000)

        # --- STATE B ---
        print("📸 Capturing 'State B'...")
        await page.screenshot(path=SCREENSHOT_AFTER_PATH, full_page=True)
        with open(DOM_AFTER_PATH, "w", encoding="utf-8") as f:
            f.write(minify_dom(await page.content()))

        # --- LOG ---
        log_data = {
            "trigger_element_html": trigger_html,
            "state_A_screenshot": SCREENSHOT_BEFORE_PATH,
            "state_B_screenshot": SCREENSHOT_AFTER_PATH,
            "state_B_dom": DOM_AFTER_PATH
        }
        with open(INTERACTION_LOG_PATH, "w", encoding="utf-8") as f:
            json.dump(log_data, f, indent=2)

        await browser.close()
        return True


async def scrape_page(url: str):
    await scrape_page_interactive(url)