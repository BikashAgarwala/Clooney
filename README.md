# 🤖 Clooney - The Web App Cloning Agent

**"Clooney"** is an advanced agentic system designed to replicate the frontend of complex web applications. It leverages a multimodal Large Language Model (Gemini) to analyze a target webpage and iteratively build a high-fidelity, functional clone using **Next.js** and **Tailwind CSS**.

Clooney specializes in using a **Hybrid-Model Architecture** and an **Intelligent Assembler** to achieve high accuracy and reliability in frontend generation.

---

## 🚀 Quick Start

1.  **Clone the Repository**
    ```bash
    git clone https://github.com/BikashAgarwala/Clooney.git
    cd clooney-agent
    ```

2.  **Install Python & Node Dependencies**
    ```bash
    # Install Python packages
    pip install -r requirements.txt
    playwright install
    
    # Install pnpm (Node package manager)
    npm install -g pnpm
    ```

3.  **Set Up Environment**
    Copy the API key template and add your Google AI Studio API key.
    ```bash
    cp .env.template .env
    # nano .env
    ```

4.  **Authenticate with Target (One-Time Setup)**
    This step secures the session cookie needed for authenticated scraping.
    ```bash
    # This script must be customized for your target domain (e.g., Asana).
    python setup_auth.py 
    ```

5.  **Run the Agent 🚀**
    The agent observes the target URL, thinks, and builds the cloned app in the `/output` folder.
    ```bash
    # ⚠️ IMPORTANT: Update the TARGET_URL in run_agent.py first!
    python run_agent.py
    ```

6.  **Run Evaluation & Testing ✅**
    This script boots the cloned app, opens a browser, and runs the visual and CSS integrity tests.
    ```bash
    python evaluation/run_evaluation.py
    ```

---

## 🏗️ Agent Architecture: The Hybrid Approach

Clooney operates on a robust, multi-stage "Observe -> Think -> Act" loop optimized for reliability and token efficiency. 

### 1. Observe (`agent/observer.py`)
This stage establishes the ground truth for the agent:
* **Playwright Session:** Logs into the target site (using the saved session state).
* **Static Context:** Captures a full-page screenshot and a minified, token-optimized HTML DOM for structural reference.
* **Interactive Context (for UX):** Probes the page for interactive elements and captures "before" and "after" visual/DOM snapshots (stored in `interaction_log.json`) to inform the refinement step.

### 2. Think (`agent/thinker.py`)
The Thinking stage uses a hybrid model strategy to balance speed and code quality:

* **Structure Analysis (Gemini Flash):** A fast `gemini-2.5-flash` call analyzes the page to identify a **mutually exclusive list** of high-level components (e.g., `['Sidebar', 'Header', 'MainContent']`).
* **Component Generation (Gemini Pro):** An iterative loop uses the high-quality **`gemini-2.5-pro`** model to generate code for each component. Prompts include strict rules for:
    * **Pixel-Perfect Styling:** High-fidelity Tailwind CSS matching the screenshot.
    * **No Hallucinations:** Strict rules against generating placeholders or irrelevant content.
    * **Dependencies:** Output includes a JSON comment (`// {"dependencies": [...]}`).
* **Layout Assembly (Gemini Flash):** The agent generates the entire `page.tsx` file using a subsequent `gemini-2.5-flash` call, allowing the AI to intelligently decide how to structure and position the individual components without hardcoded Python logic.
* **Refinement Loop (UX Integration):** A final, critical step uses the **static code + interactive snapshots** to analyze the user's intended functionality (e.g., a modal open) and inject necessary React hooks (`useState`) and event handlers into the static files.

### 3. Act (`agent/actor.py`)
The Actor script builds the application based on the AI's output:

* **File Writing:** Takes the component map and the AI-generated `page.tsx` and writes them to the `/output/cloned_app` directory.
* **Dynamic Dependency Injection:** It reads the consolidated `all_dependencies` set collected from the AI's JSON comments and dynamically runs `pnpm install` *only* for the packages required for the generated code. This maximizes flexibility and prevents installation bloat.

---

## 💡 Design Decisions & Reliability

* **Hybrid Model Strategy:** Using Flash for low-complexity tasks (structure, layout) and Pro for high-value tasks (detailed component code, final refinement) minimizes latency and optimizes usage against API rate limits.
* **Handling Complexity (504 Errors):** For complex components (Sidebar, Task List), the system implements a **Decoupling Strategy**. A fast **Flash** call generates a simplified **structural scaffold** first, and the **Pro** model then styles that scaffold. This breaks the single, complex task that causes `504 Deadline Exceeded` errors.
* **Reliability Over Autonomy:** The system favors programmatic solutions for core infrastructure (e.g., file writing, dependency management) and uses the LLM for creative/analytical tasks (code generation, layout placement). This hybrid approach ensures the final application is always runnable, even if an intermediate AI call fails.
* **Rate-Limit Management:** The `run_agent.py` orchestrates asynchronous calls with deliberate delays (`asyncio.sleep(20)` or `60s` on 429) as a necessary handler for free-tier usage constraints.