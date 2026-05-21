import asyncio
import sys
import shutil
import typer
from rich import print
from rich.prompt import Prompt, Confirm
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.syntax import Syntax
from app.scanner import scan_site
from app.llm_client import LLMClient
from app.test_case_parser import parse_test_cases
import os
import subprocess
from datetime import datetime

app = typer.Typer()
console = Console()

# ── Directory Paths ──────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAYWRIGHT_TESTS_DIR = os.path.join(BASE_DIR, "playwright_tests")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")
GENERATED_CODE_DIR = os.path.join(BASE_DIR, "generated_code")
LOGS_DIR = os.path.join(BASE_DIR, "logs")


def ensure_dirs():
    """Create required directories if they don't exist."""
    for d in [PLAYWRIGHT_TESTS_DIR, REPORTS_DIR, UPLOADS_DIR, GENERATED_CODE_DIR, LOGS_DIR]:
        os.makedirs(d, exist_ok=True)


def check_environment():
    """Display environment status on startup."""
    ensure_dirs()

    # ── Python Version ──
    py_version = sys.version.split()[0]

    # ── Playwright Status ──
    # Playwright automatically respects PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH env var
    playwright_ok = False
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True)
            b.close()
        playwright_ok = True
    except Exception:
        playwright_ok = False

    # ── Ollama Status ──
    ollama_ok = False
    local_models = []
    try:
        local_models = LLMClient.list_local_models()
        ollama_ok = bool(local_models)
    except Exception:
        ollama_ok = False

    # ── Build Status Table ──
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column(style="bold", width=22)
    table.add_column()

    table.add_row("Python", f"[green]✓[/green] {py_version}" if py_version else "[red]✗[/red]")
    table.add_row("Virtual Env", f"[green]✓[/green] active" if os.environ.get(
        "VIRTUAL_ENV") else "[yellow]⚠[/yellow] none")
    if ollama_ok and local_models:
        ollama_status = f"[green]✓[/green] running ({len(local_models)} models)"
    elif not ollama_ok:
        ollama_status = "[red]✗[/red] not detected"
    else:
        ollama_status = "[yellow]⚠[/yellow] running (no models)"
    table.add_row("Ollama", ollama_status)
    table.add_row("Playwright", f"[green]✓[/green] browsers ready" if playwright_ok else "[red]✗[/red] not installed")

    print(Panel(table, title="[bold cyan]Environment Status[/bold cyan]", border_style="cyan"))

    if local_models:
        model_table = Table(title="Available Local Models", box=None, padding=(0, 2))
        model_table.add_column("#", style="dim", width=3)
        model_table.add_column("Model")
        for i, m in enumerate(local_models, 1):
            model_table.add_row(str(i), m)
        console.print(model_table)

    internet_models = LLMClient.list_internet_models()
    imodel_table = Table(title="Available Internet / API Models", box=None, padding=(0, 2))
    imodel_table.add_column("#", style="dim", width=3)
    imodel_table.add_column("Model")
    for i, m in enumerate(internet_models, 1):
        imodel_table.add_row(str(i), m)
    console.print(imodel_table)

    print()


def extract_code_block(script: str) -> str:
    """Extract code from markdown code blocks."""
    if "```python" in script:
        return script.split("```python")[1].split("```")[0].strip()
    elif "```" in script:
        return script.split("```")[1].split("```")[0].strip()
    return script.strip()


def save_report(task_id: str, task_desc: str, status: str, output_file: str, error: str = None):
    """Save execution report to reports/ directory."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report_path = os.path.join(REPORTS_DIR, f"report_{task_id}.txt")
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
    return report_path


def save_log(entry: str):
    """Append a log entry to logs/ directory."""
    log_path = os.path.join(LOGS_DIR, "automation.log")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(log_path, "a") as f:
        f.write(f"[{timestamp}] {entry}\n")


def run_script_with_retry(script_path: str, max_retries: int = 2) -> tuple:
    """
    Run a script with retry logic.
    Returns (success: bool, output: str, error: str).
    """
    for attempt in range(1, max_retries + 1):
        print(f"  [blue]Attempt {attempt}/{max_retries}...[/blue]")
        try:
            venv_python = os.path.join(BASE_DIR, ".venv", "bin", "python")
            if not os.path.exists(venv_python):
                venv_python = "python"

            result = subprocess.run(
                [venv_python, script_path],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode == 0:
                return (True, result.stdout, None)

            error_msg = result.stderr or result.stdout
            print(f"  [yellow]Attempt {attempt} failed: {error_msg[:200]}...[/yellow]")

            if attempt < max_retries:
                retry = Confirm.ask(
                    f"  Retry?",
                    default=True
                )
                if not retry:
                    return (False, result.stdout, error_msg)

        except subprocess.TimeoutExpired:
            print(f"  [yellow]Attempt {attempt} timed out.[/yellow]")
            error_msg = "Script execution timed out (120s)"
            if attempt < max_retries:
                retry = Confirm.ask(
                    f"  Retry?",
                    default=True
                )
                if not retry:
                    return (False, "", error_msg)
        except Exception as e:
            return (False, "", str(e))

    return (False, "", "All retry attempts failed")


@app.command()
def start():
    """
    Start the interactive AutomationTSAI flow.
    """
    print("[bold magenta]╔══════════════════════════════════════╗[/bold magenta]")
    print("[bold magenta]║         AutomationTSAI               ║[/bold magenta]")
    print("[bold magenta]║    AI-Powered Test Automation        ║[/bold magenta]")
    print("[bold magenta]╚══════════════════════════════════════╝[/bold magenta]")
    print()

    check_environment()

    # 1. Select Model Source
    source = Prompt.ask("Choose model source", choices=["local", "internet"], default="local")

    if source == "local":
        print("[blue]Fetching local Ollama models...[/blue]")
        models = LLMClient.list_local_models()
        if not models:
            print("[bold red]No local Ollama models found. Please ensure Ollama is running.[/bold red]")
            return
        model_name = Prompt.ask("Select a local model", choices=models)
        provider = "ollama"
    else:
        models = LLMClient.list_internet_models()
        model_name = Prompt.ask("Select an internet model", choices=models)
        provider = "gemini"

    # 2. Get Website Link
    url = Prompt.ask("Enter the testing website link")

    # 3. Get Test Cases Source
    input_mode = Prompt.ask(
        "How do you want to provide test cases?",
        choices=["manual", "file"],
        default="manual"
    )

    tasks = []
    if input_mode == "manual":
        task = Prompt.ask("Enter the automation task")
        tasks.append({"Task": task, "ID": "custom"})
    else:
        file_path = Prompt.ask("Enter the path to your Excel/CSV file")
        if not os.path.exists(file_path):
            print(f"[bold red]File not found: {file_path}[/bold red]")
            return

        # Copy file to uploads/
        ensure_dirs()
        try:
            shutil.copy2(file_path, os.path.join(UPLOADS_DIR, os.path.basename(file_path)))
            print(f"[dim]Copied to uploads/[/dim]")
        except Exception:
            pass

        try:
            tasks = parse_test_cases(file_path)
            print(f"[green]Parsed {len(tasks)} test cases from file.[/green]")
        except Exception as e:
            print(f"[bold red]Error parsing file: {e}[/bold red]")
            return

    # 4. Scan Site
    print(f"\n[bold blue]Scanning site:[/bold blue] {url}")
    save_log(f"Scanning site: {url}")
    context = asyncio.run(scan_site(url))

    if "Error" in context:
        print(f"[bold red]{context}[/bold red]")
        save_log(f"Site scan failed: {context}")
        return

    print(f"[green]✓[/green] Site scanned successfully")
    save_log(f"Site scanned: {url}")

    # 5. Generate and Run Scripts
    client = LLMClient(provider=provider, model_name=model_name)

    for i, t in enumerate(tasks):
        task_desc = t.get('Task', 'Unknown Task')
        task_id = t.get('ID', f'task_{i}')
        print(f"\n[bold yellow]─" + "─" * 50)
        print(f"  Task {task_id}: {task_desc}")
        print(f"─" * 52 + "[/bold yellow]")

        try:
            # ── Generate ──
            print("[blue]Generating Playwright script...[/blue]")
            save_log(f"Generating script for task {task_id}")
            raw_script = client.generate_script(task_desc, f"URL: {url}\n\n{context}")
            script = extract_code_block(raw_script)

            # Save to generated_code/
            gen_path = os.path.join(GENERATED_CODE_DIR, f"{task_id}.py")
            with open(gen_path, "w") as f:
                f.write(script)
            print(f"[green]✓[/green] Generated code saved to generated_code/{task_id}.py")

            # ── Code Review ──
            print("\n[bold cyan]Generated Script Preview:[/bold cyan]")
            syntax = Syntax(script, "python", theme="monokai", line_numbers=True)
            console.print(syntax)

            if Confirm.ask("Do you want to review/modify the code before running?", default=False):
                print("[yellow]Code modification instructions:[/yellow]")
                print("  The script has been saved to [bold]generated_code/{task_id}.py[/bold]")
                print("  You can edit it directly, then continue when ready.")
                input("  Press Enter when you've finished editing...")

                # Re-read the modified script
                with open(gen_path, "r") as f:
                    script = f.read()
                print("[green]✓[/green] Modified code loaded")

            # Save final version to playwright_tests/
            ensure_dirs()
            output_file = os.path.join(PLAYWRIGHT_TESTS_DIR, f"test_{task_id}.py")
            with open(output_file, "w") as f:
                f.write(script)
            print(f"[green]✓[/green] Script saved to: {output_file}")

            # ── Run ──
            run_it = Confirm.ask(f"Do you want to run test_{task_id}.py now?", default=True)
            if run_it:
                print(f"[blue]Running test_{task_id}.py...[/blue]")
                save_log(f"Running script: test_{task_id}.py")

                success, stdout, error = run_script_with_retry(output_file)

                if success:
                    print(f"[bold green]✓ Task {task_id} completed successfully![/bold green]")
                    save_log(f"Task {task_id} completed successfully")

                    # Print output preview
                    if stdout:
                        print(f"\n[dim]Output:[/dim]")
                        for line in stdout.strip().split("\n")[-10:]:
                            print(f"  {line}")
                else:
                    error_msg = error or "Unknown error"
                    print(f"[bold red]✗ Task {task_id} failed:[/bold red] {error_msg[:300]}")
                    save_log(f"Task {task_id} failed: {error_msg}")

                # Save report
                report_path = save_report(
                    task_id, task_desc,
                    "PASSED" if success else "FAILED",
                    output_file,
                    None if success else (error or "Unknown error")
                )
                print(f"[dim]Report saved: {report_path}[/dim]")

        except Exception as e:
            error_msg = f"Error processing task {task_id}: {e}"
            print(f"[bold red]{error_msg}[/bold red]")
            save_log(error_msg)
            save_report(task_id, task_desc, "ERROR", "", str(e))

    # ── Summary ──
    print(f"\n[bold magenta]─" + "─" * 50)
    print("  Automation Complete")
    print(f"─" * 52 + "[/bold magenta]")
    print(f"  Scripts:    {PLAYWRIGHT_TESTS_DIR}")
    print(f"  Reports:    {REPORTS_DIR}")
    print(f"  Logs:       {LOGS_DIR}")


if __name__ == "__main__":
    app()
