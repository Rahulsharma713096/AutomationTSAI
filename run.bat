@echo off
setlocal enabledelayedexpansion

REM ═══════════════════════════════════════════════
REM AutomationTSAI - Startup Script (Windows)
REM ═══════════════════════════════════════════════

echo.
echo   ╔══════════════════════════════════════╗
echo   ║         AutomationTSAI               ║
echo   ║    AI-Powered Test Automation        ║
echo   ╚══════════════════════════════════════╝
echo.

REM ── Step 1: Check Python ──────────────────────
echo [1/6] Checking Python...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python not found. Please install Python 3.14+ from https://python.org
    pause
    exit /b 1
)
for /f "delims=" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo   ✓ %PYVER%

REM ── Step 2: Check uv ──────────────────────────
echo [2/6] Checking uv (Python package manager)...
uv --version >nul 2>&1
if %errorlevel% neq 0 (
    echo   ⚠ uv not found. Installing via pip...
    python -m pip install uv
    if %errorlevel% neq 0 (
        echo ERROR: Failed to install uv. Install manually from https://docs.astral.sh/uv/
        pause
        exit /b 1
    )
    echo   ✓ uv installed
) else (
    for /f "delims=" %%i in ('uv --version 2^>^&1') do set UVVER=%%i
    echo   ✓ !UVVER!
)

REM ── Step 3: Create Virtual Environment ────────
echo [3/6] Setting up virtual environment...
if not exist ".venv" (
    uv venv
    echo   ✓ Virtual environment created
) else (
    echo   ✓ Virtual environment exists
)

REM ── Step 4: Install Dependencies ──────────────
echo [4/6] Installing dependencies...
call .venv\Scripts\activate.bat
uv sync >nul 2>&1
if %errorlevel% neq 0 (
    pip install -r requirements.txt
)
echo   ✓ Dependencies installed

REM ── Step 5: Check Playwright ──────────────────
echo [5/6] Checking Playwright browsers...
python -c "from playwright.sync_api import sync_playwright; sync_playwright().__enter__().chromium.launch(headless=True).close()" >nul 2>&1
if %errorlevel% neq 0 (
    echo   ⚠ Playwright browsers not found. Installing Chromium...
    python -m playwright install chromium
    if %errorlevel% equ 0 (
        echo   ✓ Playwright browsers installed
    ) else (
        echo   ⚠ Could not install Playwright. You may need to run: playwright install chromium
    )
) else (
    echo   ✓ Playwright browsers are installed
)

REM ── Step 6: Launch Application ────────────────
echo [6/6] Starting AutomationTSAI...
echo.
python -m app.main

echo.
echo AutomationTSAI has exited.
pause
