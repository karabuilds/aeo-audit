"""Render the HTML report to a one-page US Letter PDF with Playwright (Chromium)."""

from __future__ import annotations

import asyncio
import os
import re
from pathlib import Path


class PDFUnavailable(Exception):
    pass


INSTALL_HELP = (
    "PDF output needs Playwright and Chromium:\n"
    '  pip install -e ".[pdf]"\n'
    "  playwright install chromium\n"
    "If Chromium is already installed somewhere else, set AEO_AUDIT_CHROMIUM to its path.\n"
    "The HTML report was still written. You can also open it in a browser and print to PDF."
)

# Inter with TrueType outlines (Fontsource build, SIL Open Font License, see fonts/OFL.txt).
# Chromium embeds a system Inter installed as .otf (CFF outlines) as Type 3 fonts, which
# some PDF viewers, including several phone and in-app viewers, cannot display.
FONT_DIR = Path(__file__).parent / "fonts"
FONT_WEIGHTS = (400, 500, 600, 700)

# A report that runs slightly long is scaled down to fit one page, never below this.
MIN_SCALE = 0.85
SCALE_STEP = 0.01

# Browser paths that container images commonly set. AEO_AUDIT_CHROMIUM wins over all of them.
BROWSER_ENV_VARS = ("AEO_AUDIT_CHROMIUM", "CHROME_BIN", "CHROME_PATH")


def font_css(font_dir: Path = FONT_DIR) -> str:
    """@font-face rules that load the bundled Inter files in place of any system copy."""
    rules = []
    for weight in FONT_WEIGHTS:
        path = font_dir / f"inter-latin-{weight}-normal.woff2"
        if path.exists():
            rules.append(
                "@font-face{font-family:'Inter';font-style:normal;"
                f"font-weight:{weight};src:url('{path.resolve().as_uri()}') format('woff2')}}"
            )
    return "".join(rules)


def browser_candidates() -> list[str | None]:
    """Executables to try, in order. None means Playwright's own browser."""
    explicit = os.environ.get("AEO_AUDIT_CHROMIUM")
    if explicit:
        return [explicit]
    found = [os.environ[v] for v in BROWSER_ENV_VARS[1:] if os.environ.get(v)]
    return [None, *dict.fromkeys(found)]


def scales() -> list[float]:
    steps = round((1 - MIN_SCALE) / SCALE_STEP)
    return [round(1 - i * SCALE_STEP, 2) for i in range(steps + 1)]


async def _render(html_path: Path, pdf_path: Path) -> int:
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise PDFUnavailable(INSTALL_HELP) from exc
    async with async_playwright() as p:
        browser = None
        error: Exception | None = None
        for executable in browser_candidates():
            try:
                browser = await p.chromium.launch(executable_path=executable)
                break
            except Exception as exc:
                error = exc
        if browser is None:
            raise PDFUnavailable(
                f"Could not start Chromium ({type(error).__name__}).\n{INSTALL_HELP}"
            ) from error
        try:
            page = await browser.new_page()
            await page.goto(html_path.resolve().as_uri(), wait_until="load")
            css = font_css()
            if css:
                await page.add_style_tag(content=css)
            await page.evaluate("document.fonts.ready")
            await page.emulate_media(media="print")
            pages = 0
            for scale in scales():
                await page.pdf(path=str(pdf_path), format="Letter", print_background=True,
                               prefer_css_page_size=True, scale=scale)  # fmt: skip
                pages = pdf_page_count(pdf_path)
                if pages == 1:
                    break
            return pages
        finally:
            await browser.close()


def render_pdf(html_path: Path, pdf_path: Path) -> int:
    """Write the PDF, scaled down slightly if needed to fit one page. Returns the page count."""
    return asyncio.run(_render(html_path, pdf_path))


def pdf_page_count(pdf_path: Path) -> int:
    data = pdf_path.read_bytes()
    return len(re.findall(rb"/Type\s*/Page(?!s)", data))


def has_type3_fonts(pdf_path: Path) -> bool:
    """True if the PDF embeds Type 3 fonts, which some viewers cannot display."""
    return re.search(rb"/Subtype\s*/Type3", pdf_path.read_bytes()) is not None
