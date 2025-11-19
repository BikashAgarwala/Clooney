import asyncio
import sys
import os
import re

from agent.observer import scrape_page_interactive
from agent.thinker import (
    get_page_structure,
    generate_component_code_pro,
    generate_component_code_flash,
    scaffold_component_flash,
    generate_smart_page_layout,
    parse_code_response,
    read_dom_file,
    load_image,
    refine_for_interactivity,
    load_interaction_data,
    load_generated_code
)
from agent.actor import build_app

# --- ⚠️ UPDATE THIS URL ---
TARGET_URL = "https://app.asana.com/0/YOUR_PROJECT_ID/YOUR_BOARD_ID"
# -------------------------

OUTPUT_DIR = "output/cloned_app"
STATIC_DOM_PATH = "storage/dom/state_A_before.html"
STATIC_IMG_PATH = "storage/screenshots/state_A_before.png"


def sanitize_component_name(name: str) -> str:
    """Removes spaces and invalid chars (like '{', '}') from component name."""
    name = re.sub(r"\s+", "", name)
    name = re.sub(r"[^a-zA-Z0-9_]", "", name)
    return name


async def main():
    if "YOUR_PROJECT_ID" in TARGET_URL:
        print("❌ ERROR: Please update 'TARGET_URL'")
        sys.exit(1)

    print("--- 🚀 CLOONEY AGENT: STARTING ---")

    # --- STEP 1: OBSERVE ---
    print("\n--- STEP 1: OBSERVING ---")
    if not os.path.exists("storage/interaction_log.json"):
        await scrape_page_interactive(TARGET_URL)
    else:
        print("   -> Using existing observation files.")
    print("✅ Observation complete.")

    # --- STEP 2: ANALYZE ---
    print("\n--- STEP 2: THINKING (Analyzing Structure) ---")
    dom_content = read_dom_file(STATIC_DOM_PATH)
    image = load_image(STATIC_IMG_PATH)

    if not dom_content or not image:
        print("❌ Error: Could not load assets.")
        return

    component_list = await get_page_structure(dom_content, image)
    if not component_list: return

    # --- STEP 3: GENERATE COMPONENTS ---
    print("\n--- STEP 3: THINKING (Generating Components) ---")
    component_code_map = {}
    all_dependencies = set()

    for i, component_name in enumerate(component_list):
        sanitized_name = sanitize_component_name(component_name)

        print(f"\n   [{i + 1}/{len(component_list)}] Generating: {component_name} ({sanitized_name})")

        context_for_pro = dom_content

        is_complex = "Sidebar" in component_name or "Content" in component_name or "List" in component_name or "Project" in component_name

        if is_complex:
            # Step 3.1: SCAFFOLDING (Fast/Cheap Pre-Analysis)
            scaffold_code = await scaffold_component_flash(sanitized_name, dom_content, image)
            if scaffold_code:
                print("   -> ✅ Scaffold created. Using scaffold as context for Pro.")
                context_for_pro = scaffold_code
            else:
                print("   -> ⚠️ Scaffold failed. Falling back to original DOM for Pro.")

        # Step 3.2: GENERATE HIGH-FIDELITY CODE
        raw_response = await generate_component_code_pro(sanitized_name, context_for_pro, image)

        if not raw_response:
            print(f"   ⚠️ Pro failed. Trying Flash...")
            await asyncio.sleep(2)
            raw_response = await generate_component_code_flash(sanitized_name, dom_content, image)

        code, dependencies = parse_code_response(raw_response)

        if code:
            component_code_map[sanitized_name] = code
            all_dependencies.update(dependencies)
            print(f"   -> ✅ Code generated for {component_name}")
        else:
            print(f"   -> ❌ Failed to generate {component_name}")

        # Rate Limit Safety
        if i < len(component_list) - 1:
            print(f"   -> ⏳ Waiting 20s for rate limit...")
            await asyncio.sleep(20)

    # --- STEP 3.5: LAYOUT ---
    print("\n--- STEP 3.5: THINKING (Smart Layout Assembly) ---")
    layout_code = await generate_smart_page_layout(list(component_code_map.keys()), image)
    parsed_layout, layout_deps = parse_code_response(layout_code)

    if parsed_layout:
        print("✅ Smart Layout generated.")
        component_code_map["app/page.tsx"] = parsed_layout
        all_dependencies.update(layout_deps)

    # --- STEP 4: ACT ---
    print("\n--- STEP 4: ACTING (Building Static App) ---")
    build_app(component_code_map, all_dependencies, OUTPUT_DIR)

    # --- STEP 5: REFINE ---
    print("\n--- STEP 5: REFINING FOR INTERACTIVITY ---")
    interaction_data = load_interaction_data()
    if interaction_data:
        static_code_map = load_generated_code(OUTPUT_DIR)
        interaction_diff_map = await refine_for_interactivity(static_code_map, interaction_data)

        if interaction_diff_map:
            print(f"   -> Overwriting {len(interaction_diff_map)} files...")
            for file_path, new_code in interaction_diff_map.items():
                full_path = os.path.join(OUTPUT_DIR, file_path)
                try:
                    with open(full_path, "w", encoding="utf-8") as f:
                        f.write(new_code)
                    print(f"      -> Updated {file_path}")
                except Exception as e:
                    print(f"❌ Error: {e}")
        else:
            print("   -> No changes returned (Refinement failed).")

    print("\n--- 🥳 AGENT RUN SUCCESSFUL ---")
    print(f"   -> App ready in: '{OUTPUT_DIR}'")
    print(f"   -> To run it: ")
    print(f"      1. cd {OUTPUT_DIR}")
    print(f"      2. pnpm install  (if you haven't)")
    print(f"      3. pnpm run dev")
    print("---------------------------------")


if __name__ == "__main__":
    asyncio.run(main())