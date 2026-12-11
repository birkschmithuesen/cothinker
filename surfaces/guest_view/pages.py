# CoThinker — surfaces/guest_view/pages.py: the public results pages (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Port of the previous results server's page renderers: the overview (poster
carousel), the prologue page, the prologue as text and the thought map page.
Markup, class names and links are kept as they were; every word comes from the
strings dict `s`, every image from the entry's served poster name."""
from __future__ import annotations

import html

from .graph_svg import render_svg


def _img(entry: dict, prefix: str) -> str | None:
    p = entry.get("poster")
    return f'{prefix}plakat/{p["served"]}' if p else None


def results_title(entry: dict, s: dict) -> str:
    p = entry.get("poster")
    if p and p.get("title"):
        return p["title"]
    return s["table"].format(nn=entry["table"])


def results_head(title: str, language: str, prefix: str) -> str:
    return f'''<!DOCTYPE html>
<html lang="{html.escape(language)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<meta name="referrer" content="no-referrer">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="{prefix}tokens.css">
<link rel="stylesheet" href="{prefix}guest_view.css">
</head>'''


def render_results_slide(entry: dict, s: dict, index: int) -> str:
    nn = entry["table"]
    poster = entry.get("poster")
    table_label = html.escape(s["table"].format(nn=nn))
    title = html.escape(results_title(entry, s))
    parts = [f'<li class="rg-slide" id="t-{nn}" data-table="{nn}">',
             f'  <a class="rg-link" href="tisch/{nn}/" aria-label="'
             + (f'{title} – {table_label}' if title != table_label else table_label) + '">']
    if poster:
        w = poster.get("width") or 768
        h = poster.get("height") or 1088
        src = html.escape(_img(entry, ""))
        lazy = "eager" if index < 3 else "lazy"
        parts.append(f'    <img class="rg-img" src="{src}" alt="{title}" width="{w}" height="{h}" '
                     f'loading="{lazy}" decoding="async">')
    else:
        parts.append('    <span class="rg-placeholder" role="img" aria-label="' + title + '">'
                     f'<span class="rg-ph-table">{table_label}</span>'
                     f'<span class="rg-ph-title">{html.escape(s["story_heading"])}</span></span>')
    cap = [f'<span class="rg-cap-table">{table_label}</span>']
    if poster and poster.get("title") and not poster.get("titled"):
        cap.append(f'<span class="rg-cap-title">{title}</span>')
    cap.append(f'<span class="rg-cap-cta">{html.escape(s["results_open"])}</span>')
    parts.append(f'    <span class="rg-cap">{"".join(cap)}</span>')
    parts.append("  </a>")
    parts.append("</li>")
    return "\n".join(parts)


def render_results_page(entries: list[dict], s: dict, language: str) -> str:
    slides = [render_results_slide(e, s, i) for i, e in enumerate(entries)]
    dots = "".join(
        f'<a class="rg-dot" href="#t-{e["table"]}" data-i="{i}" '
        f'aria-label="{html.escape(s["table"].format(nn=e["table"]))}"></a>'
        for i, e in enumerate(entries))
    empty_hidden = " hidden" if entries else ""
    nav = ""
    if len(entries) > 1:
        nav = (f'<div class="rg-nav">'
               f'<button type="button" class="rg-arrow rg-prev" aria-label="{html.escape(s["results_prev"])}">'
               f'<span aria-hidden="true">←</span></button>'
               f'<nav class="rg-dots">{dots}</nav>'
               f'<button type="button" class="rg-arrow rg-next" aria-label="{html.escape(s["results_next"])}">'
               f'<span aria-hidden="true">→</span></button></div>')
    return f'''{results_head(s["results_title"], language, "")}
<body class="rg-gallery">
<header class="rg-header">
<p class="rg-kicker">{html.escape(s["results_kicker"])}</p>
<h1 class="rg-title">{html.escape(s["results_title"])}</h1>
<p class="rg-intro">{html.escape(s["results_intro"])}</p>
</header>
<main class="rg-main">
<ul class="rg-track" id="rg-track" tabindex="0" aria-label="{html.escape(s["results_title"])}">
{"".join(x + chr(10) for x in slides)}</ul>
{nav}
<p class="rg-empty"{empty_hidden}>{html.escape(s["results_empty"])}</p>
</main>
<footer class="rg-footer"><p>{html.escape(s["results_footer"])}</p></footer>
<script src="results.js"></script>
</body>
</html>
'''


def wrap_verbatim(text: str, ranges) -> str:
    valid = []
    for r in ranges or []:
        if isinstance(r, list) and len(r) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in r):
            a, b = r
            if 0 <= a < b <= len(text):
                valid.append((a, b))
    valid.sort()
    accepted, last_end = [], -1
    for a, b in valid:
        if a >= last_end:
            accepted.append((a, b))
            last_end = b
    out, pos = [], 0
    for a, b in accepted:
        out.append(html.escape(text[pos:a]))
        out.append('<span class="app-verbatim">' + html.escape(text[a:b]) + "</span>")
        pos = b
    out.append(html.escape(text[pos:]))
    return "".join(out)


def render_entry(entry: dict, s: dict, page_language: str, link_prefix: str, img_src: str | None) -> str:
    nn = entry["table"]
    lang = html.escape(entry.get("language") or page_language)
    table_label = html.escape(s["table"].format(nn=nn))
    poster = entry.get("poster")
    parts = [f'<article class="app-entry" id="tisch-{nn}" data-table="{nn}" lang="{lang}">',
             '  <figure class="app-poster">']
    if poster:
        alt = html.escape(poster.get("title") or s["table"].format(nn=nn))
        parts.append(f'    <img class="app-poster-img" src="{html.escape(img_src)}" alt="{alt}" loading="lazy">')
    else:
        pending = html.escape(s["poster_pending"])
        parts.append(f'    <div class="app-poster-placeholder" role="img" aria-label="{pending}"></div>')
    parts.append("  </figure>")
    cap = [f'<span class="app-card-table">{table_label}</span>']
    if poster and poster.get("title"):
        cap.append(f'<span class="app-card-title">{html.escape(poster["title"])}</span>')
    parts.append(f'  <figcaption class="app-card-cap">{"".join(cap)}</figcaption>')
    parts.append('  <div class="app-story">')
    parts.append(f'    <p class="app-story-kicker">{table_label}</p>')
    parts.append(f'    <h2 class="app-story-heading">{html.escape(s["story_heading"])}</h2>')
    parts.append(f'    <p class="app-narration">{wrap_verbatim(entry["narration"], None)}</p>')
    for ln in entry["lines"]:
        parts.append(f'    <p class="app-line"><span class="app-role">{html.escape(ln["role"])}:</span> '
                     f'{wrap_verbatim(ln["text"], ln.get("verbatim"))}</p>')
    parts.append(f'    <p class="app-ending">{wrap_verbatim(entry["ending"], None)}</p>')
    parts.append(f'    <p class="app-actions"><a href="{link_prefix}{nn}.txt" download>{html.escape(s["save"])}</a></p>')
    parts.append(f'    <button type="button" class="app-back" data-action="back">{html.escape(s["back"])}</button>')
    parts.append("  </div>")
    parts.append("</article>")
    return "\n".join(parts)


def render_results_prologue_page(entry: dict, s: dict, language: str) -> str:
    nn = entry["table"]
    article = render_entry(entry, s, language, link_prefix="../", img_src=_img(entry, "../../"))
    title = results_title(entry, s)
    poster = entry.get("poster")
    cls = " rg-titled" if poster and poster.get("titled") else ""
    back = html.escape(s["results_back"])
    head = results_head(f'{title} – {s["results_title"]}', language, "../../")
    return f'''{head}
<body class="rg-prologue{cls}">
<nav class="rg-top"><a class="rg-back" href="../../#t-{nn}">← {back}</a>
<a class="rg-back rg-graph-link" href="graph/">{html.escape(s["results_graph"])} →</a></nav>
<header class="rg-pheader">
<p class="rg-kicker">{html.escape(s["table"].format(nn=nn))} · {html.escape(s["story_heading"])}</p>
<h1 class="rg-ptitle">{html.escape(title)}</h1>
</header>
<main id="entries" data-mode="single">
{article}
</main>
<nav class="rg-bottom"><a class="rg-back" href="../../#t-{nn}">← {back}</a></nav>
<footer class="rg-footer"><p>{html.escape(s["results_footer"])}</p></footer>
</body>
</html>
'''


def render_text(entry: dict, s: dict) -> str:
    nn = entry["table"]
    parts = [s["txt_heading"].format(nn=nn), "", entry["narration"], ""]
    parts.extend(f'{ln["role"]}: {ln["text"]}' for ln in entry["lines"])
    parts.append("")
    parts.append(entry["ending"])
    poster = entry.get("poster")
    if poster and poster.get("title"):
        parts.append("")
        parts.append(s["txt_poster_title"].format(title=poster["title"]))
    parts.append("")
    parts.append(s["txt_footer"])
    return "\n".join(parts) + "\n"


def render_results_graph_page(entry: dict, s: dict, language: str, icon) -> str:
    nn = entry["table"]
    data = entry.get("graph") or {"terms": [], "themes": [], "persons": []}
    label = s["results_graph"]
    table = s["table"].format(nn=nn)
    title = results_title(entry, s)
    kicker = table if title == table else f"{table} · {title}"
    head = results_head(f'{label} – {title} – {s["results_title"]}', language, "../../../")
    if data.get("terms"):
        svg = render_svg(data, f"{label} – {table}", icon)
        body = (f'<div class="tg-frame" id="tg-frame">{svg}</div>'
                f'<p class="tg-hint">{html.escape(s["results_graph_hint"])}</p>')
    else:
        body = f'<p class="rg-empty tg-empty">{html.escape(s["results_graph_empty"])}</p>'
    return f'''{head}
<body class="rg-prologue rg-graph">
<nav class="rg-top"><a class="rg-back" href="../">← {html.escape(s["results_prologue"])}</a>
<a class="rg-back" href="../../../#t-{nn}">{html.escape(s["results_back"])}</a></nav>
<header class="rg-pheader">
<p class="rg-kicker">{html.escape(kicker)}</p>
<h1 class="rg-ptitle">{html.escape(label)}</h1>
<p class="rg-intro tg-intro">{html.escape(s["results_graph_intro"])}</p>
</header>
<main class="tg-main">
{body}
</main>
<footer class="rg-footer"><p>{html.escape(s["results_footer"])}</p></footer>
<script src="../../../results-graph.js"></script>
</body>
</html>
'''
