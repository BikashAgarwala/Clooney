import asyncio
import sys
import os
import re
from agent.observer import scrape_page
from agent.thinker import (
    get_page_structure,
    generate_component_code_pro,
    generate_component_code_flash,
    parse_code_response,
    read_dom_file,
    load_image
)
from agent.actor import build_app

# --- ⚠️ UPDATE THIS URL ---
TARGET_URL = "https://app.asana.com/0/YOUR_PROJECT_ID/YOUR_BOARD_ID"
# -------------------------

# Define the output directory for the actor
OUTPUT_DIR = "output/cloned_app"


def sanitize_component_name(name: str) -> str:
    """Removes spaces and invalid chars from component name."""
    name = re.sub(r"\s+", "", name)
    name = re.sub(r"[^a-zA-Z0-9_]", "", name)
    return name


async def main():
    if "YOUR_PROJECT_ID" in TARGET_URL:
        print("=" * 50)
        print(f"❌ ERROR: Please update the 'TARGET_URL' in {os.path.basename(__file__)}")
        print("=" * 50)
        sys.exit(1)

    print("--- 🚀 CLOONEY AGENT: STARTING ---")

    # --- STEP 1: OBSERVE ---
    print("\n--- STEP 1: OBSERVING ---")
    if not os.path.exists("storage/screenshots/asana_page.png"):
        await scrape_page(TARGET_URL)
    else:
        print("   -> Using existing observation files in /storage.")
    print("✅ Observation complete.")

    # --- STEP 2: THINK (Part 1 - Get Structure) ---
    print("\n--- STEP 2: THINKING (Analyzing Structure) ---")
    dom_content = read_dom_file()
    image = load_image()

    component_list = await get_page_structure(dom_content, image)
    if not component_list:
        print("❌ Agent failed at Thinking (Structure) step.")
        return

    # --- STEP 3: THINK (Part 2 - Iterative Loop) ---
    print("\n--- STEP 3: THINKING (Generating Components) ---")
    component_code_map = {}
    all_dependencies = set()

    for component_name in component_list:

        raw_response = await generate_component_code_pro(component_name, dom_content, image)
        if not raw_response:
            print(f"⚠️  Thinker (Pro) failed for <{component_name} />. Falling back to 'Flash' model...")
            await asyncio.sleep(5)
            raw_response = await generate_component_code_flash(component_name, dom_content, image)

        code, dependencies = parse_code_response(raw_response, component_name)

        print(f"   -> Waiting 15s to avoid 'gemini-pro' rate-limit...")
        await asyncio.sleep(15)

        if not code:
            print(f"❌ Agent failed to generate code for <{component_name} /> (both Pro and Flash failed). Skipping.")
            continue

        sanitized_name = sanitize_component_name(component_name)
        component_code_map[sanitized_name] = code
        all_dependencies.update(dependencies)

    if len(component_code_map) != len(component_list):
        print("❌ Agent failed to generate all components. Aborting.")
        return

    print(f"✅ Thinking complete. All component code generated.")
    print(f"   -> Total dependencies found: {list(all_dependencies)}")

    # --- STEP 4: ACT ---
    print("\n--- STEP 4: ACTING ---")
    try:
        build_app(
            component_code_map=component_code_map,
            all_dependencies=all_dependencies,
            output_dir=OUTPUT_DIR
        )
    except Exception as e:
        print(f"❌ Agent failed at Acting step: {e}")
        return
    print("✅ Acting complete. App built.")

    print("\n--- 🥳 AGENT RUN SUCCESSFUL ---")
    print(f"   -> Your cloned app is ready in: '{OUTPUT_DIR}'")
    print(f"   -> To run it: ")
    print(f"      1. cd {OUTPUT_DIR}")
    print(f"      2. pnpm install  (if you haven't)")
    print(f"      3. pnpm run dev")
    print("---------------------------------")


if __name__ == "__main__":
    asyncio.run(main())