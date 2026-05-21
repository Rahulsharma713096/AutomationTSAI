# Project Instructions: AutomationTSAI

## Architecture
- The application is a CLI tool managed by `uv`.
- It supports switching between Ollama (local) and remote LLMs (Gemini).
- It uses Playwright to "scan" websites (including local ones) to extract DOM context for AI.
- It supports generating test scripts from manual input or Excel/CSV files.

## Conventions
- Use `uv` for environment and dependency management.
- Use `playwright` for browser automation.
- Use `ollama` for local models and `google-generativeai` for Gemini.
- Follow PEP 8 style guidelines.

## Usage
1. **Install dependencies and setup environment:**
   ```bash
   # Install uv if not present
   curl -LsSf https://astral.sh/uv/install.sh | sh
   # Sync environment
   uv sync
   ```
2. **Start the interactive application:**
   ```bash
   uv run main.py
   ```
3. **Workflow:**
   - Select model source: **local** (Ollama) or **internet** (Gemini).
   - If local, it will fetch and list models from your running Ollama instance.
   - Enter the target website URL (e.g., `http://localhost:8000`).
   - Provide test cases: **manual** text or **file** (Excel/CSV).
   - The tool scans the site, generates Playwright scripts, and asks if you want to run them immediately.

## Troubleshooting
- **Playwright on Ubuntu 26.04:** If `uv run playwright install` fails, you may need to install a browser like Google Chrome or Chromium manually using `apt` and configure Playwright to use the system executable.
- **Ollama:** Ensure the Ollama service is running if you select the local source.
- **API Keys:** For Gemini, set `GOOGLE_API_KEY` in a `.env` file or export it.
