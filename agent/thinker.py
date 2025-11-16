import os
import google.generativeai as genai
from dotenv import load_dotenv
import PIL.Image
import json
import asyncio

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise EnvironmentError("GOOGLE_API_KEY not found. Please add it to your .env file.")
genai.configure(api_key=api_key)

SCREENSHOT_PATH = "storage/screenshots/asana_page.png"
DOM_PATH = "storage/dom/asana_page.html"


# --- HELPER FUNCTIONS ---

def read_dom_file():
    """Reads the cleaned DOM file."""
    with open(DOM_PATH, "r", encoding="utf-8") as f:
        return f.read()


def load_image():
    """Loads the screenshot image."""
    return PIL.Image.open(SCREENSHOT_PATH)


async def call_gemini_async(model_name: str, prompt_parts: list, is_json: bool = False):
    """A helper function to call the Gemini API, with retries."""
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

            response = await model.generate_content_async(
                prompt_parts,
                generation_config=generation_config
            )
            return response.text

        except Exception as e:
            print(f"❌ Error during Google AI API call (Attempt {attempt + 1}/{max_retries}): {e}")
            if "504" in str(e):
                print("   -> 504 Deadline Exceeded. Server is overloaded or task is too complex.")
                if attempt < max_retries - 1:
                    print("   -> Waiting 10 seconds before retry...")
                    await asyncio.sleep(10)
            elif attempt < max_retries - 1:
                print("   -> Retrying in 5 seconds...")
                await asyncio.sleep(5)

            if attempt == max_retries - 1:
                print("   -> Max retries reached. Failing this component.")
                return None
    return None


# --- AGENT FUNCTIONS ---

async def get_page_structure(dom_content: str, img: PIL.Image.Image):
    """
    Step 1: Asks the 'flash' AI to get a SIMPLE LIST of components.
    """
    print("🧠 Thinker (Step 1): Analyzing page structure...")

    prompt_parts = [
        "You are a senior frontend architect. Your job is to analyze a webpage screenshot and its DOM to identify the **main, high-level structural components**.",
        "Your goal is to return the **minimal set of the largest components** that make up the page. Do not list small, granular elements (e.g., instead of 'Logo', 'Searchbar', and 'ProfileIcon', just list 'Header').",
        "Based on the screenshot and DOM, return a JSON object with a single key 'components', which is a list of strings.",
        "**CRITICAL RULES:**",
        "1. The list must contain **no duplicates**.",
        "2. Component names MUST be single-word `PascalCase` strings (e.g., 'ProjectHeader', 'TaskList'). **DO NOT use spaces or hyphens.**",
        "Example: { \"components\": [\"Sidebar\", \"Header\", \"ProjectKanbanBoard\"] }",
        "\n--- DOM ---",
        dom_content,
        "\n--- SCREENSHOT ---",
        img,
        "Please return only the JSON object."
    ]

    response_text = await call_gemini_async(
        'gemini-2.5-flash',
        prompt_parts,
        is_json=True
    )

    if not response_text:
        return None

    try:
        data = json.loads(response_text)
        components = data.get("components")
        if not components or not isinstance(components, list):
            print(f"❌ Thinker: AI returned invalid JSON structure: {response_text}")
            return None

        print(f"✅ Thinker: Page structure identified: {components}")
        return components
    except json.JSONDecodeError:
        print(f"❌ Thinker: Failed to decode JSON response: {response_text}")
        return None


async def generate_component_code_pro(component_name: str, dom_content: str, img: PIL.Image.Image):
    """
    Step 2a: Asks the 'pro' AI to generate high-quality code.
    """
    print(f"🧠 Thinker (Pro): Generating code for <{component_name} />...")

    system_prompt = f"""
    You are an expert, world-class frontend engineer. Your task is to generate code for a single React component: `{component_name}`.

    **ACCURACY IS YOUR #1 PRIORITY.**

    RULES:
    1.  **STYLING:** You *must* match the screenshot.
        * **Colors:** Match colors precisely. Use Tailwind shades or hex codes.
        * **Fonts:** Match font weights and sizes.
        * **Spacing:** Match all padding and margins.
    2.  **'use client';:** If you use *any* React Hooks (like `useState`), you MUST add `'use client';` as the *very first line*.
    3.  **DEPENDENCIES:** After 'use client;' (if needed), write a single-line JSON comment listing all external NPM dependencies.
        Example: `// {{"dependencies": ["lucide-react"]}}`
        If none, write: `// {{"dependencies": []}}`
    4.  **DEFENSIVE CODE:** If you use a variable in the JSX (like `projectName.length`), you MUST initialize it with a default value to prevent `undefined` errors.
    5.  **IMPORTS:** You MUST include all necessary imports.
    6.  **CLEAN OUTPUT:** Your output MUST be *only* the raw `.tsx` code. **DO NOT write ```tsx or ```. DO NOT write any explanations.**
    7.  **EXPORT:** Export the component as a default export (e.g., `export default function {component_name}() {{...}}`).
    """

    prompt_parts = [
        system_prompt,
        "\n--- DOM (for reference) ---",
        dom_content,
        "\n--- SCREENSHOT (for reference) ---",
        img,
        f"Please generate the code for the `{component_name}` component now, following all rules."
    ]

    return await call_gemini_async('gemini-2.5-pro', prompt_parts)


async def generate_component_code_flash(component_name: str, dom_content: str, img: PIL.Image.Image):
    """
    Step 2b: Asks the 'flash' AI to generate fast, lower-quality code as a fallback.
    """
    print(f"🧠 Thinker (Flash Fallback): Generating code for <{component_name} />...")

    system_prompt = f"""
    You are a fast frontend engineer. Your task is to generate code for a single React component: `{component_name}`.

    **ACCURACY IS YOUR #1 PRIORITY.**

    RULES:
    1.  **STYLING:** You *must* match the screenshot.
        * **Colors:** Match colors precisely. Use Tailwind shades or hex codes.
        * **Fonts:** Match font weights and sizes.
        * **Spacing:** Match all padding and margins.
    2.  **'use client';:** If you use *any* React Hooks (like `useState`), you MUST add `'use client';` as the *very first line*.
    3.  **DEPENDENCIES:** After 'use client;' (if needed), write a single-line JSON comment listing all external NPM dependencies.
        Example: `// {{"dependencies": ["lucide-react"]}}`
        If none, write: `// {{"dependencies": []}}`
    4.  **DEFENSIVE CODE:** If you use a variable in the JSX (like `projectName.length`), you MUST initialize it with a default value to prevent `undefined` errors.
    5.  **IMPORTS:** You MUST include all necessary imports.
    6.  **CLEAN OUTPUT:** Your output MUST be *only* the raw `.tsx` code. **DO NOT write ```tsx or ```. DO NOT write any explanations.**
    7.  **EXPORT:** Export the component as a default export (e.g., `export default function {component_name}() {{...}}`).
    """

    prompt_parts = [
        system_prompt,
        "\n--- DOM (for reference) ---",
        dom_content,
        "\n--- SCREENSHOT (for reference) ---",
        img,
        f"Please generate the code for the `{component_name}` component now, following all rules."
    ]

    return await call_gemini_async('gemini-2.5-flash', prompt_parts)


def parse_code_response(raw_response: str, component_name: str):
    """
    Parses the raw LLM response into code and dependencies.
    """
    if not raw_response:
        return None, []

    dependencies = []
    generated_code = ""
    use_client = False

    try:
        lines = raw_response.split('\n')

        json_line_index = -1

        for i, line in enumerate(lines):
            stripped_line = line.strip()
            if stripped_line.startswith("//") and "dependencies" in stripped_line:
                try:
                    json_str = stripped_line.lstrip("//")
                    dep_data = json.loads(json_str)
                    dependencies = dep_data.get("dependencies", [])
                    json_line_index = i
                except json.JSONDecodeError:
                    pass
            elif stripped_line == "'use client';" or stripped_line == '"use client";':
                use_client = True

        code_lines = []
        for i, line in enumerate(lines):
            stripped_line = line.strip()
            if i == json_line_index: continue
            if stripped_line == "```" or stripped_line == "```tsx": continue
            code_lines.append(line)

        generated_code = "\n".join(code_lines).strip()

        if not use_client and (
                "useState" in generated_code or "useEffect" in generated_code or "useRef" in generated_code):
            print(f"⚠️ Thinker: AI forgot 'use client' for <{component_name} />. Adding it automatically.")
            generated_code = f"'use client';\n\n{generated_code}"

        print(f"✅ Thinker: Code for <{component_name} /> parsed (Dependencies: {dependencies})")
        return generated_code, dependencies

    except Exception as e:
        print(f"❌ Thinker: Error parsing dependencies for <{component_name} />. {e}")
        return generated_code, []