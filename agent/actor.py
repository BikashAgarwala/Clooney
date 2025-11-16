import os
import shutil
import subprocess

TEMPLATE_DIR = "cloned_app_template"

def build_app(component_code_map: dict, all_dependencies: set, output_dir: str):
    """
    Creates the final Next.js app from the components, layout, and dependencies.
    This function INTELLEGENTLY builds the page.tsx.
    """
    print(f"🎬 Actor: Starting iterative build in '{output_dir}'...")

    # 1. Clean up
    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)

    # 2. Copy template
    try:
        print(f"   -> Copying template from '{TEMPLATE_DIR}'...")
        ignore_patterns = shutil.ignore_patterns('node_modules', '.next', 'package-lock.json', 'pnpm-lock.yaml')
        shutil.copytree(TEMPLATE_DIR, output_dir, ignore=ignore_patterns)
    except Exception as e:
        print(f"❌ Error copying template: {e}")
        return

    # 3. Create /components directory
    components_dir = os.path.join(output_dir, "app", "components")
    os.makedirs(components_dir, exist_ok=True)

    # 4. Write each component file
    print("   -> Writing component files...")
    for component_name, code in component_code_map.items():
        file_path = os.path.join(components_dir, f"{component_name}.tsx")
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(code)
            print(f"      -> Created app/components/{component_name}.tsx")
        except Exception as e:
            print(f"❌ Error writing component {component_name}: {e}")

    # 5. --- THIS IS THE "INTELLIGENT ASSEMBLER" LAYOUT LOGIC ---
    print("   -> Assembling smart layout in app/page.tsx...")

    # Sort components into layout slots
    sidebar_comp = None
    header_comp = None
    other_comps = []

    component_names = list(component_code_map.keys())

    for name in component_names:
        if "sidebar" in name.lower():
            sidebar_comp = name
        elif "header" in name.lower() and "project" not in name.lower():
            header_comp = name
        else:
            other_comps.append(name)

    # Build the import strings
    imports = ""
    for name in component_names:
        imports += f"import {name} from './components/{name}';\n"

    # Build the JSX string with a proven, hard-coded layout
    jsx = f"""
'use client';

import React from 'react';
{imports}

export default function Home() {{
  return (
    <main className="flex h-screen bg-white text-gray-900">
      {f'<aside className="w-64 h-full flex-shrink-0 bg-[#25282F]"><{sidebar_comp} /></aside>' if sidebar_comp else ''}

      <div className="flex-1 flex flex-col h-full overflow-auto">
        {f'<header className="sticky top-0 z-10"><{header_comp} /></header>' if header_comp else ''}

        <div className="flex-1 flex flex-col">
          {''.join([f"<{comp} />" for comp in other_comps])}
        </div>
      </div>
    </main>
  );
}}
"""

    # Write the new page.tsx
    target_page_path = os.path.join(output_dir, "app", "page.tsx")
    try:
        with open(target_page_path, "w", encoding="utf-8") as f:
            f.write(jsx)
        print("   -> Successfully wrote smart layout to app/page.tsx")
    except Exception as e:
        print(f"❌ Error writing main page.tsx: {e}")
        return

    # 6. Install dependencies
    print("   -> Installing dependencies (pnpm install)... (This will be fast)")
    try:
        install_command = ["pnpm", "install"]

        if all_dependencies:
            install_command.extend(list(all_dependencies))
            print(f"   -> Installing base + AI-detected dependencies: {list(all_dependencies)}...")
        else:
            print("   -> Installing base dependencies...")

        subprocess.run(
            install_command,
            cwd=output_dir,
            check=True,
            capture_output=True  # Hide the log
        )
        print("   -> Install complete (fast!).")

    except subprocess.CalledProcessError as e:
        if e.errno == 2:
            print("❌ Error: 'pnpm' command not found.")
            print("   Please run 'npm install -g pnpm' to install it globally.")
        else:
            print(f"❌ Error installing dependencies: {e.stderr.decode()}")
        return

    print("✅ Actor: Build complete.")