"""Render a markdown file to PDF (tables, code, SVG images).

    uv run --no-project --with markdown --with weasyprint python host/md2pdf.py coreink-power.md coreink-power.pdf
"""
import sys, pathlib, markdown, weasyprint
src = pathlib.Path(sys.argv[1]).resolve()
body = markdown.markdown(src.read_text(), extensions=["tables", "fenced_code", "sane_lists"])
css = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm;
        @bottom-center { content: counter(page) " / " counter(pages); font-size: 8pt; color: #888; } }
body { font-family: "DejaVu Sans", Helvetica, Arial, sans-serif; font-size: 9.5pt; line-height: 1.45; color: #222; }
h1 { font-size: 18pt; margin: 0 0 6pt; } h2 { font-size: 13pt; margin-top: 16pt; border-bottom: 1px solid #ddd; padding-bottom: 2pt; }
h3 { font-size: 11pt; margin-top: 12pt; } h2, h3 { break-after: avoid; }
table { border-collapse: collapse; margin: 6pt 0; font-size: 8.5pt; break-inside: avoid; }
th, td { border: 1px solid #ccc; padding: 2.5pt 5pt; text-align: left; vertical-align: top; } th { background: #f2f2f2; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.5pt; background: #f4f4f4; padding: 0 2pt; }
pre { background: #f4f4f4; padding: 6pt; font-size: 8pt; white-space: pre-wrap; break-inside: avoid; } pre code { background: none; padding: 0; }
img { max-width: 100%; } p:has(img) { break-inside: avoid; }
blockquote { border-left: 3px solid #ccc; margin-left: 0; padding-left: 8pt; color: #555; }
a { color: #1d5fb0; text-decoration: none; }
"""
html = f"<!doctype html><html><head><meta charset='utf-8'><title>{src.stem}</title><style>{css}</style></head><body>{body}</body></html>"
weasyprint.HTML(string=html, base_url=str(src.parent)).write_pdf(sys.argv[2])
