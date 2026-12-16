"""PDF rendering: bundled TrueType fonts, browser lookup and fitting one page."""

from __future__ import annotations

from pathlib import Path

import pytest

from aeo_audit.report import pdf
from tests.test_report import _chromium_available


def test_font_css_points_at_bundled_truetype_files() -> None:
    css = pdf.font_css()
    for weight in pdf.FONT_WEIGHTS:
        assert f"font-weight:{weight}" in css
        assert (pdf.FONT_DIR / f"inter-latin-{weight}-normal.woff2").exists()
    assert css.count("@font-face") == len(pdf.FONT_WEIGHTS)
    assert (pdf.FONT_DIR / "OFL.txt").exists()


def test_bundled_fonts_have_truetype_outlines() -> None:
    fonttools = pytest.importorskip("fontTools.ttLib")
    pytest.importorskip("brotli")
    for weight in pdf.FONT_WEIGHTS:
        font = fonttools.TTFont(pdf.FONT_DIR / f"inter-latin-{weight}-normal.woff2")
        assert "glyf" in font and "CFF " not in font


def test_explicit_browser_path_is_the_only_candidate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AEO_AUDIT_CHROMIUM", "/opt/browsers/chromium")
    monkeypatch.setenv("CHROME_BIN", "/usr/bin/chromium")
    assert pdf.browser_candidates() == ["/opt/browsers/chromium"]


def test_common_browser_variables_are_tried_after_playwright(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("AEO_AUDIT_CHROMIUM", raising=False)
    monkeypatch.setenv("CHROME_BIN", "/usr/bin/chromium")
    monkeypatch.setenv("CHROME_PATH", "/usr/bin/chromium")
    assert pdf.browser_candidates() == [None, "/usr/bin/chromium"]


def test_scales_step_down_to_the_floor() -> None:
    s = pdf.scales()
    assert s[0] == 1.0
    assert s[-1] == pdf.MIN_SCALE
    assert s == sorted(s, reverse=True)


@pytest.mark.skipif(not _chromium_available(), reason="Playwright Chromium not installed")
def test_slightly_long_page_is_scaled_to_fit(tmp_path: Path) -> None:
    # About 1.08 Letter pages of text at full size, like a report with long findings.
    lines = "".join(f"<p>Line {i} of a report that runs a little long.</p>" for i in range(60))
    html = tmp_path / "long.html"
    html.write_text(
        "<html><head><style>@page{size:Letter;margin:0.5in}"
        "body{font-family:Inter;font-size:11pt;margin:0}p{margin:0;line-height:17px}</style>"
        f"</head><body>{lines}</body></html>",
        encoding="utf-8",
    )
    out = tmp_path / "long.pdf"
    assert pdf.render_pdf(html, out) == 1
    assert not pdf.has_type3_fonts(out)
