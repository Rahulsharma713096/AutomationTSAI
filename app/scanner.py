import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup


async def scan_site(url: str):
    """
    Scans a local website and returns a simplified DOM structure.
    """
    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch(headless=True)
        except Exception as e:
            return f"Error launching browser: {e}. Please ensure Playwright browsers are installed."

        page = await browser.new_page()
        try:
            await page.goto(url, timeout=30000)
            await page.wait_for_load_state("networkidle")

            content = await page.content()

            soup = BeautifulSoup(content, "html.parser")

            # Remove scripts, styles, and other non-essential tags
            for script_or_style in soup(["script", "style", "meta", "link", "noscript"]):
                script_or_style.decompose()

            # Simplify attributes to keep context small
            for tag in soup.find_all(True):
                allowed_attrs = ['id', 'class', 'name', 'type',
                                 'placeholder', 'role', 'aria-label', 'value', 'href']
                attrs = {k: v for k, v in tag.attrs.items() if k in allowed_attrs}
                tag.attrs = attrs

            return soup.prettify()

        except Exception as e:
            return f"Error scanning site: {e}"
        finally:
            await browser.close()


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        print(asyncio.run(scan_site(sys.argv[1])))
