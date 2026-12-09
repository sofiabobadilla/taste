#!/usr/bin/env python3
"""Build index.html, a self-contained viewer for the readings in readings/.

Usage: python3 build.py   (standard library only; then open index.html)
"""
import html
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
READINGS = ROOT / "readings"
OUT = ROOT / "index.html"


def parse(path):
    text = path.read_text(encoding="utf-8")
    meta, body = {}, text
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if m:
        body = m.group(2)
        for line in m.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                meta[key.strip()] = value
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    sections, current = {}, None
    for line in body.splitlines():
        h = re.match(r"^##\s+(.*)$", line)
        if h:
            current = h.group(1).strip().lower()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    meta["_sections"] = {k: "\n".join(v).strip() for k, v in sections.items()}
    meta["_file"] = path.relative_to(ROOT).as_posix()
    return meta


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])[*_](?!\s)(.+?)(?<!\s)[*_](?![\w*])", r"<em>\1</em>", s)
    return s


def blocks(md):
    """Minimal Markdown: blockquotes, bullet lists, paragraphs."""
    out = []
    for block in re.split(r"\n\s*\n", md.strip()):
        lines = [l for l in block.splitlines() if l.strip()]
        if not lines:
            continue
        if all(l.lstrip().startswith(">") for l in lines):
            paras = "\n".join(re.sub(r"^\s*>\s?", "", l) for l in lines)
            inner = "".join(
                f"<p>{inline(' '.join(p.split()))}</p>"
                for p in re.split(r"\n\s*\n", paras) if p.strip()
            )
            out.append(("quote", f"<blockquote>{inner}</blockquote>"))
        elif all(re.match(r"^\s*[-*]\s+", l) for l in lines):
            items = "".join(
                f"<li>{inline(re.sub(r'^\s*[-*]\s+', '', l))}</li>" for l in lines
            )
            out.append(("text", f"<ul>{items}</ul>"))
        else:
            out.append(("text", f"<p>{inline(' '.join(l.strip() for l in lines))}</p>"))
    return out


def nice_date(iso):
    try:
        d = date.fromisoformat(iso)
        return f"{d.day} {d.strftime('%B %Y')}"
    except (TypeError, ValueError):
        return iso or ""


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def render(r):
    e = lambda k: html.escape(r.get(k, ""))
    frags = blocks(r["_sections"].get("fragments", ""))
    notes = blocks(r["_sections"].get("notes", ""))
    n = sum(1 for kind, _ in frags if kind == "quote")
    frag_html = "".join(h for _, h in frags) or '<p class="empty">No fragments recorded yet.</p>'
    notes_html = "".join(h for _, h in notes) or '<p class="empty">No notes yet.</p>'
    title = e("title")
    if r.get("url"):
        title = f'<a href="{e("url")}">{title}</a>'
    subtitle = f'<p class="subtitle">{inline(r["subtitle"])}</p>' if r.get("subtitle") else ""
    rid = slug(Path(r["_file"]).stem)
    article = f"""
<article id="{rid}" data-context="{e('context')}">
  <header>
    <p class="byline">{e('author')}</p>
    <h2>{title}</h2>
    {subtitle}
    <dl>
      <div><dt>Published</dt><dd>{e('publication')}{', ' if r.get('publication') and r.get('published') else ''}{nice_date(r.get('published'))}</dd></div>
      <div><dt>Read</dt><dd>{nice_date(r.get('read'))}</dd></div>
      <div><dt>Context</dt><dd>{e('context')}</dd></div>
    </dl>
  </header>
  <section class="fragments"><h3>Fragments <span>{n}</span></h3>{frag_html}</section>
  <section class="notes"><h3>Notes</h3>{notes_html}</section>
  <p class="source"><a href="{html.escape(r['_file'])}">{html.escape(r['_file'])}</a></p>
</article>"""
    nav = f"""<li data-context="{e('context')}"><a href="#{rid}">
  <span class="t">{e('title')}</span>
  <span class="m">{e('author')} · read {nice_date(r.get('read'))} · {n} fragment{'' if n == 1 else 's'}</span>
</a></li>"""
    return article, nav


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>taste</title>
<style>
:root {
  --bg: #f6f2ea; --panel: #fffdf8; --ink: #24211c; --muted: #756e62;
  --line: #e2dacb; --accent: #9a3b26; --quote: #efe8da;
  --serif: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif;
  --sans: system-ui, -apple-system, "Segoe UI", sans-serif;
}
@media (prefers-color-scheme: dark) {
  :root { --bg: #1a1815; --panel: #22201c; --ink: #ebe5d9; --muted: #a0978a;
          --line: #37332c; --accent: #e08a6f; --quote: #2a2722; }
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body { margin: 0; background: var(--bg); color: var(--ink); font-family: var(--serif);
       font-size: 18px; line-height: 1.6; }
a { color: inherit; text-decoration-color: var(--accent); text-underline-offset: 3px; }
.layout { display: grid; grid-template-columns: 300px minmax(0, 1fr); max-width: 1100px;
          margin: 0 auto; gap: 48px; padding: 48px 24px; }
aside { position: sticky; top: 48px; align-self: start; max-height: calc(100vh - 96px);
        overflow-y: auto; }
h1 { font-size: 2.4rem; margin: 0; letter-spacing: -0.02em; line-height: 1; }
.tagline { color: var(--muted); font-style: italic; margin: 8px 0 24px; font-size: 0.95rem; }
input[type=search] { width: 100%; padding: 8px 12px; font: 0.85rem var(--sans);
  color: var(--ink); background: var(--panel); border: 1px solid var(--line); border-radius: 6px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 12px 0 20px; }
.chips button { font: 0.72rem var(--sans); padding: 4px 10px; border-radius: 99px; cursor: pointer;
  border: 1px solid var(--line); background: transparent; color: var(--muted); }
.chips button[aria-pressed=true] { background: var(--accent); border-color: var(--accent); color: var(--bg); }
nav ul { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--line); }
nav a { display: block; padding: 12px 0; border-bottom: 1px solid var(--line); text-decoration: none; }
nav a:hover .t { color: var(--accent); }
nav .t { display: block; line-height: 1.3; }
nav .m, .count { display: block; font: 0.72rem var(--sans); color: var(--muted); margin-top: 4px; }
article { background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
          padding: 40px 44px; margin-bottom: 32px; scroll-margin-top: 24px; }
.byline { font: 600 0.75rem var(--sans); text-transform: uppercase; letter-spacing: 0.12em;
          color: var(--accent); margin: 0 0 8px; }
h2 { font-size: 2rem; line-height: 1.15; margin: 0; letter-spacing: -0.01em; text-wrap: balance; }
h2 a { text-decoration: none; }
h2 a:hover { text-decoration: underline; }
.subtitle { font-style: italic; color: var(--muted); margin: 12px 0 0; }
dl { display: flex; flex-wrap: wrap; gap: 12px 36px; margin: 24px 0 0; padding: 16px 0;
     border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); }
dt { font: 0.68rem var(--sans); text-transform: uppercase; letter-spacing: 0.1em; color: var(--muted); }
dd { margin: 0; font-size: 0.95rem; }
h3 { font: 600 0.75rem var(--sans); text-transform: uppercase; letter-spacing: 0.12em;
     color: var(--muted); margin: 32px 0 14px; }
h3 span { font-weight: 400; margin-left: 4px; }
blockquote { margin: 0 0 16px; padding: 18px 24px; background: var(--quote);
             border-left: 3px solid var(--accent); border-radius: 0 6px 6px 0; font-size: 1.08rem; }
blockquote p { margin: 0 0 10px; }
blockquote p:last-child { margin: 0; }
section p, section ul { margin: 0 0 14px; }
.fragments > p, .fragments > ul { font-size: 0.92rem; color: var(--muted); padding-left: 27px; }
.empty { font-size: 0.92rem; font-style: italic; color: var(--muted); padding-left: 0 !important; }
code { font-size: 0.85em; }
.source { font: 0.72rem ui-monospace, monospace; color: var(--muted); margin: 28px 0 0; }
[hidden] { display: none !important; }
@media (max-width: 800px) {
  .layout { grid-template-columns: 1fr; gap: 24px; padding: 24px 16px; }
  aside { position: static; max-height: none; }
  article { padding: 24px 20px; }
  h2 { font-size: 1.6rem; }
}
</style>
</head>
<body>
<div class="layout">
  <aside>
    <h1>taste</h1>
    <p class="tagline">Readings that have shaped my mind</p>
    <input type="search" id="q" placeholder="Search readings and fragments" aria-label="Search">
    <div class="chips" id="chips"></div>
    <nav><ul id="nav">__NAV__</ul></nav>
    <span class="count" id="count"></span>
  </aside>
  <main>__ARTICLES__<p class="empty" id="none" hidden>Nothing matches.</p></main>
</div>
<script>
const articles = [...document.querySelectorAll('article')];
const navItems = [...document.querySelectorAll('#nav li')];
const contexts = [...new Set(articles.map(a => a.dataset.context).filter(Boolean))].sort();
const chips = document.getElementById('chips');
let active = null;
if (contexts.length > 1) for (const c of contexts) {
  const b = document.createElement('button');
  b.textContent = c; b.setAttribute('aria-pressed', 'false');
  b.onclick = () => {
    active = active === c ? null : c;
    for (const x of chips.children) x.setAttribute('aria-pressed', String(x.textContent === active));
    apply();
  };
  chips.append(b);
}
function apply() {
  const q = document.getElementById('q').value.trim().toLowerCase();
  let shown = 0;
  articles.forEach((a, i) => {
    const ok = (!active || a.dataset.context === active) && (!q || a.textContent.toLowerCase().includes(q));
    a.hidden = !ok; navItems[i].hidden = !ok; shown += ok;
  });
  document.getElementById('none').hidden = shown > 0;
  document.getElementById('count').textContent =
    shown + ' of ' + articles.length + ' reading' + (articles.length === 1 ? '' : 's');
}
document.getElementById('q').addEventListener('input', apply);
apply();
</script>
</body>
</html>
"""


def main():
    readings = sorted(
        (parse(p) for p in READINGS.glob("*.md")),
        key=lambda r: (r.get("read", ""), r.get("title", "")),
        reverse=True,
    )
    rendered = [render(r) for r in readings]
    page = PAGE.replace("__ARTICLES__", "".join(a for a, _ in rendered))
    page = page.replace("__NAV__", "".join(n for _, n in rendered))
    OUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUT.name} with {len(readings)} reading(s)")


if __name__ == "__main__":
    main()
