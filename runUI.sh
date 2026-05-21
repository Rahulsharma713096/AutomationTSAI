#!/usr/bin/env bash
set -e

# ═══════════════════════════════════════════════
# AutomationTSAI - Web UI Startup Script (Linux/macOS)
# ═══════════════════════════════════════════════

BOLD='\033[1m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
MAGENTA='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${MAGENTA}${BOLD}"
echo "  ╔══════════════════════════════════════╗"
echo "  ║      AutomationTSAI - Web UI         ║"
echo "  ║    AI-Powered Test Automation        ║"
echo "  ╚══════════════════════════════════════╝"
echo -e "${NC}"

UI_PORT="${UI_PORT:-8080}"

# ── Detect OS for Chromium workaround ──────────
detect_os_and_setup_chromium() {
    if [ -n "$PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH" ]; then
        if [ -f "$PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH" ]; then
            echo -e "  ${GREEN}✓${NC} Using system Chromium at $PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH (from env)"
            return 0
        fi
    fi

    [ "$(uname -s)" != "Linux" ] && return 1

    if [ -f /etc/os-release ]; then
        . /etc/os-release
    else
        return 1
    fi

    [ "$ID" != "ubuntu" ] && return 1

    local ubuntu_version_major
    ubuntu_version_major=$(echo "$VERSION_ID" | cut -d. -f1)

    if [ "$ubuntu_version_major" -ge 24 ]; then
        echo -e "  ${YELLOW}⚠ Detected Ubuntu $VERSION_ID — may not support bundled Chromium${NC}"

        for path in /usr/bin/chromium-browser /usr/bin/chromium /snap/bin/chromium; do
            if [ -f "$path" ]; then
                export PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH="$path"
                echo -e "  ${GREEN}✓${NC} Using system Chromium at $path"
                return 0
            fi
        done

        echo -e "  ${YELLOW}⚠ Installing system Chromium...${NC}"
        if command -v apt &>/dev/null; then
            sudo apt update -qq && sudo apt install -y -qq chromium-browser 2>/dev/null || \
            sudo apt install -y -qq chromium 2>/dev/null || true
        fi

        for path in /usr/bin/chromium-browser /usr/bin/chromium /snap/bin/chromium; do
            if [ -f "$path" ]; then
                export PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH="$path"
                echo -e "  ${GREEN}✓${NC} System Chromium installed at $path"
                return 0
            fi
        done

        echo -e "  ${YELLOW}⚠ Could not install system Chromium automatically.${NC}"
        echo -e "  ${YELLOW}  Install manually: sudo apt install chromium-browser${NC}"
        return 1
    fi

    return 1
}

# ── Step 1: Check Python ─────────────────────
echo -e "${BLUE}[1/6]${NC} Checking Python..."
PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then
        PYTHON="$cmd"
        break
    fi
done

if [ -z "$PYTHON" ]; then
    echo -e "${RED}${BOLD}ERROR: Python not found. Please install Python 3.14+${NC}"
    exit 1
fi

PYTHON_VERSION=$($PYTHON --version 2>&1)
echo -e "  ${GREEN}✓${NC} $PYTHON_VERSION"

# ── Step 2: Check / Install uv ────────────────
echo -e "${BLUE}[2/6]${NC} Checking uv (Python package manager)..."
if command -v uv &>/dev/null; then
    echo -e "  ${GREEN}✓${NC} $(uv --version 2>&1)"
else
    echo -e "  ${YELLOW}⚠ uv not found. Installing...${NC}"
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.cargo/bin:$HOME/.local/bin:$PATH"
    if ! command -v uv &>/dev/null; then
        echo -e "${RED}${BOLD}ERROR: Failed to install uv. Please install manually:${NC}"
        echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
        exit 1
    fi
    echo -e "  ${GREEN}✓${NC} uv installed successfully"
fi

# ── Step 3: Create / Sync Virtual Environment ─
echo -e "${BLUE}[3/6]${NC} Setting up virtual environment..."
if [ ! -d ".venv" ]; then
    uv venv
    echo -e "  ${GREEN}✓${NC} Virtual environment created"
else
    echo -e "  ${GREEN}✓${NC} Virtual environment exists"
fi

# Activate
if [ -f ".venv/bin/activate" ]; then
    . ".venv/bin/activate"
elif [ -f ".venv/Scripts/activate" ]; then
    . ".venv/Scripts/activate"
else
    echo -e "${RED}${BOLD}ERROR: Cannot activate virtual environment${NC}"
    exit 1
fi

echo -e "  ${GREEN}✓${NC} Virtual environment activated"

# ── Step 4: Install Dependencies ──────────────
echo -e "${BLUE}[4/6]${NC} Installing dependencies..."
if command -v uv &>/dev/null; then
    uv sync
else
    pip install -r requirements.txt
fi

# Ensure FastAPI + uvicorn are installed for the web UI
if command -v uv &>/dev/null; then
    uv pip install fastapi uvicorn jinja2 aiofiles 2>/dev/null || true
else
    pip install fastapi uvicorn jinja2 aiofiles 2>/dev/null || true
fi

echo -e "  ${GREEN}✓${NC} Dependencies installed"

# ── Step 5: Check / Install Playwright ────────
echo -e "${BLUE}[5/6]${NC} Checking Playwright browsers..."

detect_os_and_setup_chromium

if [ -n "$PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH" ]; then
    export PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
fi

TEST_SCRIPT="from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    b.close()"

if echo "$TEST_SCRIPT" | $PYTHON 2>/dev/null; then
    echo -e "  ${GREEN}✓${NC} Playwright ($(playwright --version 2>/dev/null || echo 'installed'))"
else
    echo -e "  ${YELLOW}⚠ Playwright browsers not found. Trying bundled install...${NC}"
    $PYTHON -m playwright install chromium 2>/dev/null || true

    if echo "$TEST_SCRIPT" | $PYTHON 2>/dev/null; then
        echo -e "  ${GREEN}✓${NC} Playwright browsers installed"
    elif [ -n "$PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH" ]; then
        echo -e "  ${YELLOW}⚠ Could not verify Playwright with system Chromium${NC}"
    else
        echo -e "  ${YELLOW}⚠ Bundled install failed. Trying system Chromium...${NC}"
        detect_os_and_setup_chromium
        if [ -n "$PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH" ]; then
            export PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
            echo -e "  ${GREEN}✓${NC} Using system Chromium"
        else
            echo -e "  ${RED}✗${NC} Playwright setup incomplete."
            echo -e "  ${YELLOW}  Install manually: sudo apt install chromium-browser${NC}"
        fi
    fi
fi

# ── Step 6: Launch Web UI ─────────────────────
echo -e "${BLUE}[6/6]${NC} Starting AutomationTSAI Web UI..."
echo ""
echo -e "  ${GREEN}${BOLD}🌐 Web UI: http://localhost:${UI_PORT}${NC}"
echo -e "  ${CYAN}📁 Reports:    $(pwd)/reports${NC}"
echo -e "  ${CYAN}📁 Scripts:    $(pwd)/playwright_tests${NC}"
echo -e "  ${CYAN}📁 Logs:       $(pwd)/logs${NC}"
echo ""
echo -e "  ${YELLOW}Press Ctrl+C to stop the server${NC}"
echo ""

export UI_PORT
$PYTHON -m app.webui
