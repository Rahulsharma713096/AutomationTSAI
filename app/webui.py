"""
AutomationTSAI - Web UI Backend
FastAPI server providing REST endpoints and serving the web frontend.
"""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

# ── Project Paths ─────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
PLAYWRIGHT_TESTS_DIR = BASE_DIR / "playwright_tests"
REPORTS_DIR = BASE_DIR / "reports"
UPLOADS_DIR = BASE_DIR / "uploads"
GENERATED_CODE_DIR = BASE_DIR / "generated_code"
LOGS_DIR = BASE_DIR / "logs"

for d in [PLAYWRIGHT_TESTS_DIR, REPORTS_DIR, UPLOADS_DIR, GENERATED_CODE_DIR, LOGS_DIR]:
    d.mkdir(exist_ok=True)

# ── FastAPI App Setup ─────────────────────────
app = FastAPI(title="AutomationTSAI", version="0.1.0")

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")

# ── Import app modules ────────────────────────
from app.llm_client import LLMClient
from app.test_case_parser import parse_test_cases
from app.scanner import scan_site


# ── In-Memory State ───────────────────────────
class AppState:
    def __init__(self):
        self.provider: Optional[str] = None
        self.model_name: Optional[str] = None
        self.url: Optional[str] = None
        self.tasks: list = []
        self.scanned_context: Optional[str] = None
        self.generated_script: Optional[str] = None
        self.last_run_results: dict = {}


state = AppState()


# ── Helper Functions ──────────────────────────
def extract_code_block(script: str) -> str:
    """Extract code from markdown code blocks."""
    if "```python" in script:
        return script.split("```python")[1].split("```")[0].strip()
    elif "```" in script:
        return script.split("```")[1].split("```")[0].strip()
    return script.strip()


def save_report(task_id: str, task_desc: str, status: str, output_file: str = "", error: str = None) -> str:
    """Save execution report."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report_path = REPORTS_DIR / f"report_{task_id}.txt"
    with open(report_path, "w") as f:
        f.write(f"AutomationTSAI - Test Report\n")
        f.write(f"{'=' * 40}\n")
        f.write(f"Task ID:     {task_id}\n")
        f.write(f"Description: {task_desc}\n")
        f.write(f"Timestamp:   {timestamp}\n")
        f.write(f"Status:      {status}\n")
        f.write(f"Script:      {output_file}\n")
        if error:
            f.write(f"Error:       {error}\n")
    return str(report_path)


def save_log(entry: str):
    """Append a log entry."""
    log_path = LOGS_DIR / "automation.log"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(log_path, "a") as f:
        f.write(f"[{timestamp}] {entry}\n")


# ── Routes ────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Render the main dashboard page."""
    return templates.TemplateResponse("index.html", {"request": request})


# ── API: Environment Status ───────────────────

@app.get("/api/status")
async def get_status():
    """Get environment status (Python, Ollama, Playwright, etc.)."""
    py_version = sys.version.split()[0]

    # Ollama status
    ollama_ok = False
    local_models = []
    try:
        local_models = LLMClient.list_local_models()
        ollama_ok = bool(local_models)
    except Exception:
        ollama_ok = False

    # Playwright status
    playwright_ok = False
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True)
            b.close()
        playwright_ok = True
    except Exception:
        playwright_ok = False

    # Virtual env status
    venv_active = bool(os.environ.get("VIRTUAL_ENV"))

    # Internet models
    internet_models = LLMClient.list_internet_models()

    return {
        "python": py_version,
        "venv_active": venv_active,
        "ollama": {
            "running": ollama_ok or len(local_models) > 0,
            "model_count": len(local_models),
            "models": local_models,
        },
        "playwright": playwright_ok,
        "internet_models": internet_models,
    }


# ── API: Models ───────────────────────────────

@app.get("/api/models/local")
async def get_local_models():
    """List available local Ollama models."""
    models = LLMClient.list_local_models()
    return {"models": models}


@app.get("/api/models/internet")
async def get_internet_models():
    """List available internet/API models."""
    models = LLMClient.list_internet_models()
    return {"models": models}


# ── API: Configure ────────────────────────────

@app.post("/api/configure")
async def configure(data: dict):
    """Set model provider and model name."""
    provider = data.get("provider")
    model_name = data.get("model_name")

    if not provider or not model_name:
        raise HTTPException(400, "provider and model_name are required")

    state.provider = provider
    state.model_name = model_name
    save_log(f"Configured: provider={provider}, model={model_name}")
    return {"status": "ok", "provider": provider, "model_name": model_name}


# ── API: Set URL ──────────────────────────────

@app.post("/api/url")
async def set_url(data: dict):
    """Set the target website URL."""
    url = data.get("url")
    if not url:
        raise HTTPException(400, "url is required")
    state.url = url
    save_log(f"Target URL set: {url}")
    return {"status": "ok", "url": url}


# ── API: Upload Test Cases ────────────────────

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload an Excel/CSV test case file."""
    if not file.filename:
        raise HTTPException(400, "No file provided")

    dest = UPLOADS_DIR / file.filename
    with open(dest, "wb") as f:
        content = await file.read()
        f.write(content)

    try:
        tasks = parse_test_cases(str(dest))
        state.tasks = tasks
        save_log(f"Uploaded and parsed {len(tasks)} test cases from {file.filename}")
        return {"status": "ok", "task_count": len(tasks), "tasks": tasks}
    except Exception as e:
        raise HTTPException(400, f"Failed to parse file: {e}")


@app.post("/api/tasks")
async def set_tasks(data: dict):
    """Set manual test case tasks."""
    tasks = data.get("tasks", [])
    if not tasks:
        raise HTTPException(400, "tasks list is required")
    state.tasks = [{"Task": t, "ID": f"task_{i}"} for i, t in enumerate(tasks)]
    save_log(f"Set {len(tasks)} manual tasks")
    return {"status": "ok", "task_count": len(tasks)}


# ── API: Scan Site ────────────────────────────

@app.post("/api/scan")
async def scan_website(data: dict = None):
    """Scan the configured website URL."""
    url = data.get("url") if data else state.url
    if not url:
        raise HTTPException(400, "No URL configured. Set a URL first.")

    save_log(f"Scanning site: {url}")
    context = await scan_site(url)

    if "Error" in context:
        save_log(f"Site scan failed: {context}")
        raise HTTPException(500, context)

    state.scanned_context = context
    save_log(f"Site scanned: {url}")
    return {"status": "ok", "context_preview": context[:500] + "..." if len(context) > 500 else context}


@app.get("/api/context")
async def get_context():
    """Get the full scanned site context."""
    if not state.scanned_context:
        raise HTTPException(400, "No context available. Scan a site first.")
    return {"context": state.scanned_context}


# ── API: Generate Script ──────────────────────

@app.post("/api/generate")
async def generate_script(data: dict = None):
    """Generate a Playwright script for a specific task."""
    if not state.provider or not state.model_name:
        raise HTTPException(400, "Model not configured. Configure provider and model first.")
    if not state.scanned_context:
        raise HTTPException(400, "No site context available. Scan a site first.")
    if not state.tasks:
        raise HTTPException(400, "No test cases defined.")

    client = LLMClient(provider=state.provider, model_name=state.model_name)
    results = []

    for i, t in enumerate(state.tasks):
        task_desc = t.get("Task", "Unknown Task")
        task_id = t.get("ID", f"task_{i}")

        save_log(f"Generating script for task {task_id}: {task_desc}")
        raw_script = client.generate_script(
            task_desc, f"URL: {state.url}\n\n{state.scanned_context}"
        )
        script = extract_code_block(raw_script)

        # Save to generated_code/
        gen_path = GENERATED_CODE_DIR / f"{task_id}.py"
        with open(gen_path, "w") as f:
            f.write(script)

        # Save to playwright_tests/
        output_file = PLAYWRIGHT_TESTS_DIR / f"test_{task_id}.py"
        with open(output_file, "w") as f:
            f.write(script)

        file_path = str(output_file)
        state.generated_script = script
        results.append({
            "task_id": task_id,
            "task_desc": task_desc,
            "script": script,
            "file_path": file_path,
        })

    save_log(f"Generated scripts for {len(results)} tasks")
    return {"status": "ok", "results": results}


# ── API: Save Modified Script ─────────────────

@app.post("/api/save-script")
async def save_modified_script(data: dict):
    """Save a user-modified script."""
    task_id = data.get("task_id", "modified")
    script = data.get("script", "")

    if not script:
        raise HTTPException(400, "script is required")

    output_file = PLAYWRIGHT_TESTS_DIR / f"test_{task_id}.py"
    with open(output_file, "w") as f:
        f.write(script)

    state.generated_script = script
    save_log(f"Modified script saved: test_{task_id}.py")
    return {"status": "ok", "file_path": str(output_file)}


# ── API: Run Script ───────────────────────────

@app.post("/api/run")
async def run_script(data: dict):
    """Run a generated Playwright test script with retry logic."""
    file_path = data.get("file_path", "")
    task_id = data.get("task_id", "unknown")
    task_desc = data.get("task_desc", "Unknown")

    if file_path and not os.path.exists(file_path):
        raise HTTPException(400, f"Script not found: {file_path}")

    # Find the script to run
    if not file_path:
        script_files = sorted(PLAYWRIGHT_TESTS_DIR.glob(f"test_{task_id}.py"))
        if script_files:
            file_path = str(script_files[-1])
        else:
            raise HTTPException(400, "No script found to run")

    save_log(f"Running script: {file_path}")

    max_retries = data.get("max_retries", 2)
    success = False
    output = ""
    error_msg = ""

    for attempt in range(1, max_retries + 1):
        try:
            venv_python = str(BASE_DIR / ".venv" / "bin" / "python")
            if not os.path.exists(venv_python):
                venv_python = "python"

            result = subprocess.run(
                [venv_python, file_path],
                capture_output=True,
                text=True,
                timeout=120,
            )

            if result.returncode == 0:
                success = True
                output = result.stdout
                break

            error_msg = result.stderr or result.stdout
            output = result.stdout

        except subprocess.TimeoutExpired:
            error_msg = "Script execution timed out (120s)"
        except Exception as e:
            error_msg = str(e)

    status = "PASSED" if success else "FAILED"
    report_path = save_report(task_id, task_desc, status, file_path, error_msg if not success else None)

    state.last_run_results = {
        "task_id": task_id,
        "task_desc": task_desc,
        "success": success,
        "output": output[-2000:] if output else "",
        "error": error_msg,
        "file_path": file_path,
        "report_path": report_path,
    }

    save_log(f"Task {task_id}: {status}")
    return {
        "status": status,
        "success": success,
        "output": output[-2000:] if output else "",
        "error": error_msg,
        "report_path": report_path,
    }


@app.get("/api/run-results")
async def get_run_results():
    """Get the last run results."""
    if not state.last_run_results:
        return {"has_results": False}
    return {"has_results": True, **state.last_run_results}


# ── API: Reports ──────────────────────────────

@app.get("/api/reports")
async def list_reports():
    """List all saved reports."""
    reports = []
    for p in sorted(REPORTS_DIR.glob("report_*.txt"), reverse=True):
        with open(p) as f:
            content = f.read()
        reports.append({
            "path": str(p),
            "name": p.name,
            "preview": content[:300],
        })
    return {"reports": reports}


@app.get("/api/report/{report_name}")
async def get_report(report_name: str):
    """Get a specific report by filename."""
    report_path = REPORTS_DIR / report_name
    if not report_path.exists():
        # Try with report_ prefix
        report_path = REPORTS_DIR / f"report_{report_name}"
    if not report_path.exists():
        raise HTTPException(404, "Report not found")
    with open(report_path) as f:
        content = f.read()
    return {"name": report_path.name, "content": content}


# ── API: Reset ────────────────────────────────

@app.post("/api/reset")
async def reset_state():
    """Reset the application state for a new run."""
    state.__init__()
    save_log("State reset")
    return {"status": "ok"}


# ── Run ───────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("UI_PORT", 8080))
    print(f"\n  🌐 AutomationTSAI Web UI starting on http://0.0.0.0:{port}")
    print(f"  📁 Reports:    {REPORTS_DIR}")
    print(f"  📁 Scripts:    {PLAYWRIGHT_TESTS_DIR}")
    print(f"  📁 Logs:       {LOGS_DIR}\n")
    uvicorn.run(app, host="0.0.0.0", port=port)
