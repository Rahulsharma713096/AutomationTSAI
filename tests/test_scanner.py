"""Tests for app/scanner.py with mocked Playwright."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.fixture
def mock_playwright():
    """Create a mock for the entire async_playwright context manager chain."""
    # Build the async context manager __aenter__ chain
    # async with async_playwright() as p:  <- p is the playwright instance
    #     async with p.chromium.launch() as browser:
    #         async with browser.new_page() as page:

    mock_page = AsyncMock()

    mock_browser = AsyncMock()
    mock_browser.new_page = AsyncMock(return_value=mock_page)

    mock_chromium = MagicMock()
    mock_chromium.launch = AsyncMock(return_value=mock_browser)

    mock_p = MagicMock()
    mock_p.chromium = mock_chromium

    # The async_playwright() call returns a context manager
    mock_cm = MagicMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_p)
    mock_cm.__aexit__ = AsyncMock()

    return mock_cm, mock_page, mock_browser, mock_chromium


@pytest.mark.asyncio
async def test_scan_site_success(mock_playwright):
    """Successful scan should return prettified HTML."""
    mock_cm, mock_page, _, _ = mock_playwright
    mock_page.content = AsyncMock(return_value="""
    <html>
        <head><script>alert('x')</script></head>
        <body>
            <h1 id="title">Hello</h1>
            <button class="btn" onclick="submit()">Click</button>
        </body>
    </html>
    """)

    with patch("app.scanner.async_playwright", return_value=mock_cm):
        from app.scanner import scan_site
        result = await scan_site("http://localhost:8000")

    # Script tags should be removed
    assert "<script>" not in result
    assert "alert" not in result
    # Content should be there
    assert "Hello" in result
    assert "Click" in result


@pytest.mark.asyncio
async def test_scan_site_launch_error():
    """Browser launch failure should return error message."""
    mock_chromium = MagicMock()
    mock_chromium.launch = AsyncMock(side_effect=Exception("Browser not found"))

    mock_p = MagicMock()
    mock_p.chromium = mock_chromium

    mock_cm = MagicMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_p)
    mock_cm.__aexit__ = AsyncMock()

    with patch("app.scanner.async_playwright", return_value=mock_cm):
        from app.scanner import scan_site
        result = await scan_site("http://localhost:8000")

    assert "Error launching browser" in result
    assert "Browser not found" in result


@pytest.mark.asyncio
async def test_scan_site_navigation_error(mock_playwright):
    """Navigation failure should return error message."""
    mock_cm, mock_page, _, _ = mock_playwright
    mock_page.goto = AsyncMock(side_effect=Exception("Timeout"))

    with patch("app.scanner.async_playwright", return_value=mock_cm):
        from app.scanner import scan_site
        result = await scan_site("http://localhost:8000")

    assert "Error scanning site" in result
    assert "Timeout" in result
