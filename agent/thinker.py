import os
import google.generativeai as genai
from dotenv import load_dotenv
import PIL.Image
import json
import asyncio
import glob

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise EnvironmentError("GOOGLE_API_KEY not found. Please add it to your .env file.")
genai.configure(api_key=api_key)


# --- HELPER FUNCTIONS ---

def truncate_dom(dom_content: str, max_chars=80000):
    """Hard caps DOM size based on the specified limit."""
    if len(dom_content) > max_chars:
        return dom_content[:max_chars] + "\n... (DOM TRUNCATED) ..."
    return dom_content


def read_dom_file(file_path: str):
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        print(f"❌ Error reading DOM file {file_path}: {e}")
        return ""


def load_image(file_path: str, max_size=1024):
    try:
        img = PIL.Image.open(file_path)
        if max(img.size) > max_size:
            img.thumbnail((max_size, max_size), PIL.Image.Resampling.LANCZOS)
        return img
    except Exception as e:
        print(f"❌ Error loading image {file_path}: {e}")
        return None


async def call_gemini_async(model_name: str, prompt_parts: list, is_json: bool = False):
    print(f"   -> Calling Gemini ({model_name})...")

    max_retries = 2

    for attempt in range(max_retries):
        try:
            model = genai.GenerativeModel(model_name)
            generation_config = genai.types.GenerationConfig(
                candidate_count=1,
                max_output_tokens=32768,
                temperature=0.1
            )
            if is_json:
                generation_config.response_mime_type = "application/json"

            response = await model.generate_content_async(prompt_parts, generation_config=generation_config)
            return response.text

        except Exception as e:
            error_msg = str(e)
            print(f"❌ Error (Attempt {attempt + 1}/{max_retries}): {error_msg}")

            # 504 HANDLING (Fail Fast on Pro)
            if "504" in error_msg or "Deadline Exceeded" in error_msg:
                print("   -> ⚡ Server Timeout (504).")
                if "flash" not in model_name:
                    print("   -> 🚨 Aborting Pro call early.")
                    return None
                await asyncio.sleep(5)

            # 429 HANDLING (Must Wait)
            elif "429" in error_msg or "quota" in error_msg.lower():
                print("   -> 🛑 QUOTA EXCEEDED (429). Pausing for 60 seconds...")
                await asyncio.sleep(60)

            # GENERIC HANDLING
            else:
                if attempt < max_retries - 1:
                    await asyncio.sleep(5)

    return None

def load_interaction_data():
    try:
        with open("storage/interaction_log.json", "r", encoding="utf-8") as f:
            log = json.load(f)
        return {
            "img_before": load_image(log["state_A_screenshot"], max_size=512),
            "img_after": load_image(log["state_B_screenshot"], max_size=512),
            "trigger_html": log["trigger_element_html"]
        }
    except Exception:
        return None


def load_generated_code(output_dir: str):
    code_map = {}
    files = glob.glob(f"{output_dir}/app/**/*.tsx", recursive=True)
    for file_path in files:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                code_map[os.path.relpath(file_path, output_dir)] = f.read()
        except:
            pass
    return code_map


# --- AGENT FUNCTIONS (STATIC & SCAFFOLDING) ---

async def get_page_structure(dom_content: str, img: PIL.Image.Image):
    print("🧠 Thinker (Step 1): Analyzing page structure...")
    safe_dom = truncate_dom(dom_content, max_chars=60000)

    prompt_parts = [
        "You are a senior frontend architect. Analyze this webpage.",
        "Identify the main high-level components.",
        "**CRITICAL RULE:** Components must be MUTUALLY EXCLUSIVE and NON-OVERLAPPING.",
        "Return a JSON object with a single key 'components', which is a list of strings.",
        "\n--- DOM ---", safe_dom, "\n--- SCREENSHOT ---", img
    ]

    response_text = await call_gemini_async('gemini-2.5-flash', prompt_parts, is_json=True)
    if not response_text: return None

    try:
        data = json.loads(response_text)
        components = data.get("components", [])

        if components and isinstance(components[0], dict):
            component_names = [c.get('name', '') for c in components]
        else:
            component_names = components or []

        print("\n📋 COMPONENTS DETECTED:")
        for i, c in enumerate(component_names):
            print(f"   {i + 1}. Name: {c}")
        print("-" * 30 + "\n")
        return component_names
    except Exception:
        return None


# SCAFFOLDING (Step 3.1)
async def scaffold_component_flash(component_name: str, dom_content: str, img: PIL.Image.Image):
    """Uses Flash to create a simplified structural skeleton."""
    print(f"   💡 Scaffolding <{component_name}> structure...")
    safe_dom = truncate_dom(dom_content, max_chars=80000)

    prompt_parts = [
        f"You are a structural analyst. Analyze the provided DOM and screenshot for the component: {component_name}.",
        "Your task is to generate a simplified, unstyled, structural React component skeleton in raw TSX.",
        "Include the primary structural div elements, major imports, and use basic descriptive text as placeholders (NO STYLING/TAILWIND).",
        "Return ONLY the raw TSX code. Do NOT include any explanations or markdown wrappers (like ```tsx).",
        "\n--- DOM ---", safe_dom, "\n--- SCREENSHOT ---", img
    ]
    return await call_gemini_async('gemini-2.5-flash', prompt_parts)


# Step 3.2: Generation (Uses context from Scaffold or Full DOM)
async def generate_component_code_pro(component_name: str, dom_or_scaffold_context: str, img: PIL.Image.Image):
    print(f"🧠 Thinker (Pro): Generating code for <{component_name} />...")

    # Check if context is a full DOM or a pre-analyzed scaffold
    if dom_or_scaffold_context.startswith("import"):
        context_type = "SIMPLIFIED JSX SCAFFOLD"
    else:
        # Using truncation for direct DOM input to prevent 504
        max_limit = 50000
        dom_or_scaffold_context = truncate_dom(dom_or_scaffold_context, max_chars=max_limit)
        context_type = "ORIGINAL DOM"

    system_prompt = f"""
        You are an expert frontend engineer. Generate React code for: `{component_name}`.

        **CRITICAL CODE RULES:**
        1. The component MUST be exported as a **DEFAULT EXPORT** (e.g., `export default function {component_name} () {{...}}`).
        2. Add `'use client';` if necessary.

        **STYLING RULES:**
        1. 1. You MUST match flex, grid, colors, padding, margins, font sizes, font weights and other required css properties **precisely**. (Tailwind).
        2. NO PLACEHOLDERS: Do NOT render giant circles or black boxes. Use realistic dummy text/icons.
        3. STRICT BOUNDARIES: Render ONLY the content that belongs to `{component_name}`.

        Return ONLY raw .tsx code.
        """

    prompt_parts = [system_prompt, f"\n--- {context_type} ---", dom_or_scaffold_context, "\n--- SCREENSHOT ---", img]
    return await call_gemini_async('gemini-2.5-pro', prompt_parts)


async def generate_component_code_flash(component_name: str, dom_content: str, img: PIL.Image.Image):
    print(f"🧠 Thinker (Flash): Generating code for <{component_name} />...")
    safe_dom = truncate_dom(dom_content, max_chars=100000)
    system_prompt = f"Generate React code for `{component_name}`. Match styling. NO PLACEHOLDERS. Return ONLY .tsx code."
    prompt_parts = [system_prompt, "\n--- DOM ---", safe_dom, "\n--- SCREENSHOT ---", img]
    return await call_gemini_async('gemini-2.5-flash', prompt_parts)


async def generate_smart_page_layout(components: list, img: PIL.Image.Image):
    print(f"🧠 Thinker (Layout): Assembling 'page.tsx' intelligently...")
    system_prompt = f"""
        You are a Next.js expert. Assemble these components into app/page.tsx: {str(components)}

        **RULES:**
        1. Create the top-level layout that replicates the screenshot exactly.
        2. **IMPORTS:** Use RELATIVE imports (e.g. `import Header from './components/Header';`). DO NOT USE '@/' ALIASES.
        3. **STRUCTURE:** Use specific Tailwind classes (e.g., `w-[280px]`, `flex-shrink-0`, `sticky`) to enforce the **fixed sidebar width** and **sticky header position** observed in the screenshot.
        4. Return ONLY raw .tsx code.
        """

    prompt_parts = [
        system_prompt,
        "\n--- SCREENSHOT ---", img
    ]
    return await call_gemini_async('gemini-2.5-flash', prompt_parts)


def parse_code_response(raw_response: str):
    if not raw_response: return None, []
    dependencies = []
    generated_code = ""
    use_client = False
    try:
        lines = raw_response.split('\n')
        json_line_index = -1
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("//") and "dependencies" in stripped:
                try:
                    dependencies = json.loads(stripped.lstrip("//")).get("dependencies", [])
                    json_line_index = i
                except:
                    pass
            elif stripped == "'use client';" or stripped == '"use client";':
                use_client = True
        code_lines = [line for i, line in enumerate(lines) if i != json_line_index and "```" not in line]
        generated_code = "\n".join(code_lines).strip()
        if not use_client and ("useState" in generated_code or "useEffect" in generated_code):
            generated_code = f"'use client';\n\n{generated_code}"
        return generated_code, dependencies
    except:
        return generated_code, []


# --- AGENT FUNCTIONS (REFINEMENT) ---

async def refine_for_interactivity(static_code_map: dict, interaction_data: dict):
    print("🧠 Thinker (Step 5): Refining app for interactivity...")

    app_structure = "\n".join([f"--- FILE: {path} ---\n{code}\n" for path, code in static_code_map.items()])
    if len(app_structure) > 60000:
        print(f"   ✂️ Code context too large ({len(app_structure)} chars). Truncating code context to 60k...")
        app_structure = app_structure[:60000] + "\n... (TRUNCATED CODE) ..."

    system_prompt = f"""
    You are an expert React Engineer. Upgrade this STATIC app to be INTERACTIVE.
    Return a JSON object: {{ "file_path": "new_code" }}. ONLY include changed files.
    """

    prompt_parts = [
        system_prompt,
        "\n--- CODE ---", app_structure,
        "\n--- TRIGGER ---", interaction_data["trigger_html"],
        "\n--- VISUALS (Before vs After) ---", interaction_data["img_before"], interaction_data["img_after"],
        "\nReturn JSON."
    ]

    response_text = await call_gemini_async('gemini-2.5-pro', prompt_parts, is_json=True)

    if not response_text:
        print("   ⚠️ Pro model failed. Falling back to 'gemini-2.5-flash' for refinement...")
        response_text = await call_gemini_async('gemini-2.5-flash', prompt_parts, is_json=True)

    if not response_text: return {}

    try:
        return json.loads(response_text)
    except:
        return {}