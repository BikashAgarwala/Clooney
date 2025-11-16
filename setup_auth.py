import asyncio
from playwright.async_api import async_playwright
import os

AUTH_FILE = "storage/asana_auth_state.json"


async def run():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        await page.goto("https://app.asana.com/-/login")

        print("\n" + "=" * 50)
        print("ACTION REQUIRED: Please log in to Asana in the browser window.")
        print("After you see your dashboard, come back to this terminal...")
        print("...and PRESS ENTER to continue.")
        print("=" * 50 + "\n")

        # Wait for user to press Enter
        await asyncio.to_thread(input)

        print("Login detected. Saving authentication state...")

        try:
            await context.storage_state(path=AUTH_FILE)
            print(f"✅ Authentication state saved to '{AUTH_FILE}'")
        except Exception as e:
            print(f"❌ FAILED to save auth state: {e}")

        await browser.close()
        print("Browser closed.")


if __name__ == "__main__":
    if os.path.exists(AUTH_FILE):
        os.remove(AUTH_FILE)
        print("Removed old auth file.")

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("\nScript terminated by user.")