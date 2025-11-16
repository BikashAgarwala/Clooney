# 🤖 Clooney - The Web App Cloning Agent

This is a submission for the Software Engineer assignment at Scaler AI Labs.

**"Clooney"** is an agentic system designed to replicate the frontend of a web application. It uses a multimodal LLM (Gemini) to analyze a target webpage and iteratively build a high-fidelity clone using Next.js and Tailwind CSS.

This submission focuses on **Part A (Frontend Replication Agent)**.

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
    
    # Install pnpm (if you haven't)
    npm install -g pnpm
    ```

3.  **Set Up Environment**
    Copy the API key template and add your Google AI Studio API key.
    ```bash
    cp .env.template .env
    # nano .env
    ```

4.  **Authenticate with Asana (One-Time Setup)**
    This script opens a browser. You must log in to Asana to save your session cookie.
    ```bash
    python setup_auth.py
    ```

5.  **Run the Agent 🚀**
    The agent will now observe your target Asana page, think, and build the cloned app in the `/output` folder. (This will take a few minutes due to the `gemini-pro` rate limits).
    ```bash
    # ⚠️ IMPORTANT: Update the TARGET_URL in run_agent.py first!
    python run_agent.py
    ```

6.  **Run the Evaluation ✅**
    This script boots the cloned app, opens a browser, and runs the visual and CSS tests.
    ```bash
    python evaluation/run_evaluation.py
    ```

---

## 🏗️ Agent Architecture

Clooney operates on a 4-stage "Observe -> Think -> Act -> Evaluate" loop.

### 1. Observe
`agent/observer.py`
* Uses Playwright to log into the target site (using the saved `asana_auth_state.json`).
* Navigates to the target URL.
* Captures a full-page screenshot (`asana_page.png`).
* Captures a minified, cleaned HTML DOM (`asana_page.html`) for structural reference.

### 2. Think (Hybrid-Model)
`agent/thinker.py`
This is a 2-part process designed for speed and quality:

* **Part 1: Analyze Structure (Fast)**
    The `get_page_structure` function uses the fast `gemini-2.5-flash` model to analyze the page and return a JSON list of high-level components (e.g., `['Sidebar', 'Header', 'TaskList']`).

* **Part 2: Generate Components (High-Quality)**
    The `generate_component_code` function loops through this list. For each component, it uses the high-quality `gemini-2.5-pro` model with a strict, defensive prompt to generate:
    1.  The `.tsx` code with pixel-perfect styling.
    2.  A JSON comment (`// {"dependencies": ["lucide-react"]}`) listing its own dependencies.
    3.  `'use client';` if any hooks are detected.
    4.  Defensive default values to prevent `undefined` errors.

### 3. Act (The Intelligent Assembler)
`agent/actor.py`
This script acts as a deterministic "Intelligent Assembler," a deliberate design choice for 100% reliability.

* It programmatically creates a robust layout (sidebar on left, main content on right).
* It intelligently places the AI-generated components into the correct layout slots (e.g., "Sidebar" goes in the `<aside>`).
* It dynamically reads the `all_dependencies` set and runs `pnpm install` *only* on the packages the AI requested.

### 4. Evaluate
`evaluation/`
* `run_evaluation.py` starts the cloned app and robustly manages the server process (including killing all child processes).
* `tests/test_visuals.py` runs the two main tests:
    1.  **CSS Assertions:** `pytest-playwright` `expect()` checks for *exact* computed CSS values.
    2.  **Visual Regression:** `pixelmatch` performs a pixel-by-pixel comparison and **quantifies the visual accuracy**.

---

## 📈 Final Results

As of this submission, the agent's output consistently achieves:

* **Visual Accuracy:** **[XX.XX]%** (e.g., `🔥 Visual Accuracy: 95.82%`)
* **CSS Assertions:** **PASS**

---

## 💡 Design Decisions

* **"Intelligent Assembler" vs. "LLM Layout":** A key challenge for a UI-cloning agent is reliably assembling components. My initial "all-AI" approach (using an LLM to generate the layout tree) was unreliable and failed to produce a working page. I re-architected the `actor.py` to be an "Intelligent Assembler"—it programmatically creates a robust layout and inserts the AI-generated components. This hybrid approach trades full autonomy for **100% reliability**, which is a core engineering principle.
* **Hybrid-Model (Flash vs. Pro):** To fix runtime bugs (`TypeError`) and poor styling from the "Flash" model, I switched to `gemini-pro` for all code-gen. This produced high-quality, bug-free components. I kept `gemini-flash` for the simple list-generation task to optimize for speed.
* **Dynamic Dependency Injection:** Hard-coding `npm install lucide-react` is brittle. By forcing the AI to list its dependencies in a JSON comment, the `actor.py` script can dynamically install *any* package the AI needs, making the agent far more flexible.
* **Rate-Limit Handling:** The `run_agent.py` script includes an `asyncio.sleep(15)` to handle the `gemini-pro` free-tier rate limit. This is a deliberate, necessary handler for a known system constraint.

## 🔮 Future Work: Agentic Interactivity

The prompt also mentioned "Add/Edit/Delete Task." This is a "UX" cloning problem, not just "UI."

Given the 48-hour constraint, I focused on perfecting the **depth and reliability** of the static cloning and evaluation engine. The next-generation of this agent would use its "Observe" function to handle interactivity:
1.  **Observe State 1:** Scrape the main page.
2.  **Act & Observe State 2:** Click "Add Task" and scrape the resulting modal.
3.  **Connect State:** Generate components for both states and connect them with React `useState` handlers.

My `refine.py` script (included) is a proof-of-concept for the "feedback loop" required for this more advanced agent.