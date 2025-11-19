import re
import pytest
from playwright.sync_api import Page, expect
import os
from PIL import Image
from pixelmatch.contrib.PIL import pixelmatch

# --- Configuration ---
# NOTE: The original screenshot should be captured by the observer before running this.
ORIGINAL_ASANA_SCREENSHOT = "storage/screenshots/state_A_before.png"
CLONE_SCREENSHOT_PATH = "storage/screenshots/clone_page_test.png"
DIFF_PATH = "storage/screenshots/clone_diff.png"
APP_URL = "http://localhost:3000"


def test_visual_regression(page: Page):
    """
    1. Takes a screenshot of the clone and compares it to the original
       using the 'pixelmatch' library.
    """
    print(f"\nNavigating to {APP_URL} for visual test...")
    page.goto(APP_URL, wait_until="networkidle")

    page.wait_for_selector("main", timeout=5000)

    print("Taking screenshot of clone...")

    # Mask dynamic content (adjust locators based on observed ASANA structure)
    dynamic_locators = [
        page.get_by_role("heading", name="Bikash Agarwal"),  # Example User Name
        page.get_by_text(re.compile(r'\d{1,2} [A-Za-z]{3} - Today|\d{1,2} [A-Za-z]{3} - \d{1,2} [A-Za-z]{3}'))
    ]

    page.screenshot(
        path=CLONE_SCREENSHOT_PATH,
        full_page=True,
        mask=dynamic_locators
    )

    print("Loading screenshots for comparison...")

    if not os.path.exists(ORIGINAL_ASANA_SCREENSHOT):
        pytest.fail(f"Original screenshot not found at {ORIGINAL_ASANA_SCREENSHOT}. Run observer first.")

    img_a = Image.open(ORIGINAL_ASANA_SCREENSHOT).convert("RGBA")
    img_b = Image.open(CLONE_SCREENSHOT_PATH).convert("RGBA")

    # --- QUANTIFICATION STEP ---
    if img_a.size != img_b.size:
        print(f"⚠️ Warning: Image sizes differ ({img_b.size} vs {img_a.size}). Resizing clone image...")
        img_b = img_b.resize(img_a.size)

    total_pixels = img_a.size[0] * img_a.size[1]
    img_diff = Image.new("RGBA", img_a.size)

    mismatched_pixels = pixelmatch(
        img_a,
        img_b,
        output=img_diff,
        threshold=0.1
    )

    if mismatched_pixels > 0:
        img_diff.save(DIFF_PATH)
        print(f"🚨 Visual diff saved to {DIFF_PATH}")

    # --- QUANTIFICATION REPORT ---
    mismatch_percent = (mismatched_pixels / total_pixels) * 100
    accuracy_percent = 100.0 - mismatch_percent

    print(f"📊 Pixel Mismatch: {mismatched_pixels} pixels ({mismatch_percent:.2f}%)")
    print(f"🔥 Visual Accuracy: {accuracy_percent:.2f}%")

    # --- ASSERTION ---
    assert accuracy_percent > 90, \
        f"Visual Accuracy {accuracy_percent:.2f}% is below 90% threshold. See {DIFF_PATH}"

    print("✅ Visual regression test passed.")


def test_css_assertions(page: Page):
    """
    2. Checks the computed CSS properties of specific structural elements.
    """
    print(f"\nNavigating to {APP_URL} for CSS tests...")
    page.goto(APP_URL, wait_until="networkidle")

    # 1. Test 'Create' Button (Color check)
    create_button = page.get_by_role("button", name="Create")

    if create_button.count() == 0:
        pytest.fail("CSS Test: Could not find 'Create' button.")

    expect(create_button.first).to_have_css("color", "rgb(255, 255, 255)")
    print("✅ CSS Test 1: 'Create' button text color is correct.")

    # 2. Test Sidebar Width and Color (Structural Integrity Check)
    sidebar_locator = page.locator('div.w-[280px]')  # Assumes the AI used the suggested class

    if sidebar_locator.count() == 0:
        pytest.fail("CSS Test: Could not find fixed-width Sidebar element.")

    expect(sidebar_locator.first).to_have_css("width", "280px")
    print("✅ CSS Test 2: Sidebar width is correct (280px).")

    print("✅ CSS assertion tests complete.")


def test_interactive_functionality(page: Page):
    """
    3. Tests that the core user interaction (Add Task) functions correctly.
    """
    print(f"\nNavigating to {APP_URL} for UX functionality test...")
    page.goto(APP_URL, wait_until="networkidle")

    page.wait_for_selector('main', timeout=5000)

    try:
        buttons = page.get_by_role("button", name=re.compile("Add task", re.IGNORECASE))

        add_task_button = None
        for i in range(buttons.count()):
            btn = buttons.nth(i)
            if btn.is_visible():
                add_task_button = btn
                break

        if not add_task_button:
            pytest.fail("UX Test: No visible 'Add task' button found.")

    except Exception:
        pytest.fail("UX Test: Could not locate 'Add task' button via role/name.")

    print("Attempting to click 'Add task' to trigger functionality...")
    add_task_button.click()

    modal_locator = page.get_by_placeholder("Write a task name")

    try:
        expect(modal_locator).to_be_visible(timeout=5000)
        print("✅ UX Test: Clicking 'Add task' successfully revealed the task input field.")
    except AssertionError:
        pytest.fail("UX Test: Clicking 'Add task' failed to open the task input form.")

    print("✅ Functional test complete.")