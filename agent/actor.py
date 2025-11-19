import os
import shutil
import subprocess

TEMPLATE_DIR = "cloned_app_template"

def build_app(component_code_map: dict, all_dependencies: set, output_dir: str):
    """
    Writes the final app to disk.
    """
    print(f"🎬 Actor: Building app in '{output_dir}'...")

    # 1. Clean up
    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)

    # 2. Copy template
    try:
        shutil.copytree(TEMPLATE_DIR, output_dir, ignore=shutil.ignore_patterns('node_modules', '.next'))
    except Exception as e:
        print(f"❌ Error copying template: {e}")
        return

    # 3. Create /components directory
    components_dir = os.path.join(output_dir, "app", "components")
    os.makedirs(components_dir, exist_ok=True)

    # 4. Write files
    print("   -> Writing files...")
    for file_name, code in component_code_map.items():
        if file_name == "app/page.tsx":
            file_path = os.path.join(output_dir, "app", "page.tsx")
            print(f"      -> Writing SMART layout to app/page.tsx")
        else:
            file_path = os.path.join(components_dir, f"{file_name}.tsx")
            print(f"      -> Created component: {file_name}")

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(code)
        except Exception as e:
            print(f"❌ Error writing {file_name}: {e}")

    # 5. Install dependencies
    print("   -> Installing dependencies...")
    try:
        install_command = ["pnpm", "install"]
        if all_dependencies:
            install_command.extend(list(all_dependencies))

        subprocess.run(install_command, cwd=output_dir, check=True, capture_output=True)
        print("   -> Install complete.")
    except Exception as e:
        print(f"❌ Error installing dependencies: {e}")

    print("✅ Actor: Build complete.")