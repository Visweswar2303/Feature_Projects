"""Build ARCHITECTURE_AND_ALGORITHMS.{html,pdf} from the .md.

md -> HTML (Mermaid via CDN, print CSS) -> PDF via headless Chrome.
Falls back to printing manual Ctrl+P instructions if Chrome isn't found.

Run:  python -m scripts.build_docs
"""
from __future__ import annotations

import html as _html
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MD = ROOT / "ARCHITECTURE_AND_ALGORITHMS.md"
HTML = ROOT / "ARCHITECTURE_AND_ALGORITHMS.html"
PDF = ROOT / "ARCHITECTURE_AND_ALGORITHMS.pdf"

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_chrome() -> str | None:
    for c in CHROME_CANDIDATES:
        if Path(c).exists():
            return c
    for name in ("chrome", "google-chrome", "chromium", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    return None


# ---------- minimal, dependency-free Markdown -> HTML ----------
# Handles: fenced code (incl ```mermaid), ATX headings, tables, ordered/
# unordered lists, blockquotes, hr, inline code/bold/links. Good enough for
# this document; Mermaid blocks are passed through for client-side rendering.

def _inline(text: str) -> str:
    text = _html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def md_to_html_body(md: str) -> str:
    lines = md.split("\n")
    out: list[str] = []
    i = 0
    in_code = False
    code_lang = ""
    code_buf: list[str] = []

    def flush_code():
        nonlocal code_buf, code_lang
        content = "\n".join(code_buf)
        if code_lang == "mermaid":
            out.append(f'<pre class="mermaid">{_html.escape(content)}</pre>')
        else:
            out.append(f"<pre><code>{_html.escape(content)}</code></pre>")
        code_buf = []
        code_lang = ""

    while i < len(lines):
        line = lines[i]

        # fenced code
        m = re.match(r"^```(\w*)\s*$", line)
        if m and not in_code:
            in_code = True
            code_lang = m.group(1)
            i += 1
            continue
        if line.strip() == "```" and in_code:
            in_code = False
            flush_code()
            i += 1
            continue
        if in_code:
            code_buf.append(line)
            i += 1
            continue

        # tables (header | --- | rows)
        if "|" in line and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]) and "-" in lines[i + 1]:
            header = [c.strip() for c in line.strip().strip("|").split("|")]
            out.append("<table><thead><tr>")
            out.extend(f"<th>{_inline(h)}</th>" for h in header)
            out.append("</tr></thead><tbody>")
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                out.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in cells) + "</tr>")
                i += 1
            out.append("</tbody></table>")
            continue

        # headings
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            out.append(f"<h{level}>{_inline(m.group(2))}</h{level}>")
            i += 1
            continue

        # hr
        if re.match(r"^---+\s*$", line):
            out.append("<hr/>")
            i += 1
            continue

        # blockquote
        if line.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(_inline(lines[i].lstrip(">").strip()))
                i += 1
            out.append("<blockquote>" + "<br/>".join(buf) + "</blockquote>")
            continue

        # unordered list
        if re.match(r"^\s*[-*]\s+", line):
            out.append("<ul>")
            while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                item = re.sub(r"^\s*[-*]\s+", "", lines[i])
                out.append(f"<li>{_inline(item)}</li>")
                i += 1
            out.append("</ul>")
            continue

        # ordered list
        if re.match(r"^\s*\d+\.\s+", line):
            out.append("<ol>")
            while i < len(lines) and re.match(r"^\s*\d+\.\s+", lines[i]):
                item = re.sub(r"^\s*\d+\.\s+", "", lines[i])
                out.append(f"<li>{_inline(item)}</li>")
                i += 1
            out.append("</ol>")
            continue

        # blank
        if not line.strip():
            i += 1
            continue

        # paragraph
        buf = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,6}\s|```|\s*[-*]\s|\s*\d+\.\s|>|---+\s*$)", lines[i]) and "|" not in lines[i]:
            buf.append(lines[i])
            i += 1
        out.append(f"<p>{_inline(' '.join(buf))}</p>")

    if in_code:
        flush_code()
    return "\n".join(out)


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Pharma AI Intelligence Platform — Architecture & Algorithms</title>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
<script>
  window.addEventListener('load', function () {
    if (window.mermaid) {
      mermaid.initialize({ startOnLoad: true, theme: 'neutral', securityLevel: 'loose' });
    }
  });
</script>
<style>
  :root { --ink:#1e293b; --muted:#475569; --line:#e2e8f0; --accent:#0d9488; }
  * { box-sizing: border-box; }
  body { font-family: -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
         color: var(--ink); line-height: 1.6; max-width: 900px; margin: 0 auto;
         padding: 40px 32px; }
  h1 { font-size: 2rem; border-bottom: 3px solid var(--accent); padding-bottom: .3em; }
  h2 { font-size: 1.5rem; border-bottom: 2px solid var(--line); padding-bottom: .25em;
       margin-top: 2em; }
  h3 { font-size: 1.2rem; margin-top: 1.5em; }
  h4 { font-size: 1.05rem; color: var(--muted); }
  code { background: #f1f5f9; padding: .12em .35em; border-radius: 4px;
         font-family: 'JetBrains Mono', Consolas, monospace; font-size: .9em; }
  pre { background: #1e293b; color: #e2e8f0; padding: 16px; border-radius: 8px;
        overflow-x: auto; font-size: .82rem; line-height: 1.45; }
  pre code { background: transparent; color: inherit; padding: 0; }
  pre.mermaid { background: #ffffff; color: inherit; border: 1px solid var(--line);
                text-align: center; }
  table { border-collapse: collapse; width: 100%; margin: 1em 0; font-size: .9rem; }
  th, td { border: 1px solid var(--line); padding: 8px 10px; text-align: left;
           vertical-align: top; }
  th { background: #f8fafc; }
  blockquote { border-left: 4px solid var(--accent); background: #f0fdfa;
               margin: 1em 0; padding: .6em 1em; color: var(--muted); }
  hr { border: none; border-top: 1px solid var(--line); margin: 2em 0; }
  a { color: var(--accent); }
  @media print {
    body { max-width: none; padding: 0; }
    pre, table, pre.mermaid { page-break-inside: avoid; }
    h2 { page-break-before: auto; }
  }
</style>
</head>
<body>
__BODY__
</body>
</html>
"""


def main() -> int:
    if not MD.exists():
        print(f"ERROR: {MD} not found", file=sys.stderr)
        return 1

    md = MD.read_text(encoding="utf-8")
    body = md_to_html_body(md)
    HTML.write_text(PAGE.replace("__BODY__", body), encoding="utf-8")
    print(f"[ok] wrote {HTML}")

    chrome = find_chrome()
    if not chrome:
        print("[!] Chrome/Edge not found — open the HTML and Ctrl+P → Save as PDF:")
        print(f"    {HTML}")
        return 0

    url = HTML.as_uri()
    cmd = [
        chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer",
        f"--print-to-pdf={PDF}", "--virtual-time-budget=12000",
        "--run-all-compositor-stages-before-draw", url,
    ]
    print(f"[..] rendering PDF with: {Path(chrome).name}")
    try:
        subprocess.run(cmd, check=True, timeout=120,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:  # noqa: BLE001
        print(f"[!] headless print failed ({e}). Open the HTML and Ctrl+P instead:")
        print(f"    {HTML}")
        return 0

    if PDF.exists() and PDF.stat().st_size > 0:
        print(f"[ok] wrote {PDF}  ({PDF.stat().st_size // 1024} KB)")
    else:
        print("[!] PDF not produced — open the HTML and Ctrl+P instead:")
        print(f"    {HTML}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
