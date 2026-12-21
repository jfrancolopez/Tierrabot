"""Render the reviewed Markdown locally. Optional tooling; no runtime dependency."""

from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
guide = root / "docs/hardware/00-assembly.md"
html = markdown.markdown(guide.read_text(), extensions=["tables","sane_lists"])
out = root / ".local/bench.pdf"
out.parent.mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.route(
        "**/*",
        lambda route: (
            route.abort()
            if route.request.url.startswith(("http:", "https:"))
            else route.continue_()
        ),
    )
    drawing = guide.with_name("bench.svg").read_text()
    page.set_content(
        """<!doctype html><meta charset=utf-8>
    <style>
    @page {size:Letter;margin:14mm}
    body{font:10.5pt/1.32 sans-serif;color:#162936}
    a{color:inherit} h1{font-size:18pt} h2{font-size:14pt;break-after:avoid}
    li,p,tr{break-inside:avoid} li{margin:0 0 8px}
    table{width:100%;border-collapse:collapse;font-size:9pt}
    td,th{padding:5px;border:1px solid #789;vertical-align:top}
    svg{display:block;width:100%}code{font-size:9pt;overflow-wrap:anywhere}
    h2:nth-of-type(1),h2:nth-of-type(3),h2:nth-of-type(4){break-before:page}
    </style>"""
        + html
    )
    page.locator("img").evaluate("(el, svg) => el.outerHTML = svg", drawing)
    page.pdf(path=out, prefer_css_page_size=True, print_background=True)
    browser.close()
print(out)
