# surfaces/inscribe_production/guide.py
# CoThinker — InScribe production surface: the interview guide's views
# Copyright (C) 2026 the CoThinker contributors
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The interview guide (issue #358) as the group sees it: a chat bubble on
entering the interview phase, a block in the Workbench, and its own page
`/g/<token>/guide`. The guide itself is the file the interview-questions
block writes (`progress.guide_of`); the headings shown are the page's own
(`[<lang>.guide]` of page-text.toml), never the file's. No words live here."""
from __future__ import annotations

import html

from . import page
from .progress import Guide

e = html.escape


def plain_text(guide: Guide, language: str) -> str:
    text = page.page_text(language)["guide"]
    parts = []
    if guide.opening:
        parts.append(f"{text['opening']}\n{guide.opening}")
    parts.append("\n".join([text["questions"],
                            *(f"{n}. {q}" for n, q in enumerate(guide.questions, 1))]))
    if guide.closing:
        parts.append(f"{text['closing']}\n{guide.closing}")
    return "\n\n".join(parts)


def chat_text(guide: Guide, language: str) -> str:
    return page.page_text(language)["guide"]["chat_head"] + "\n\n" + plain_text(guide, language)


def workbench_block(guide: Guide, language: str) -> str:
    """The Workbench's guide entry. The byte-pinned interview effect fills its
    in-recording guide panel from the first `pre.leitfaden` of the page;
    `href="guide"` resolves against /g/<token>/ to the guide page."""
    text = page.page_text(language)["workbench"]
    return (f'<dl><dt>{e(text["guide_label"])}</dt>'
            f'<dd><pre class="leitfaden">{e(plain_text(guide, language))}</pre>'
            f'<div class="zeit"><a href="guide">{e(text["guide_link"])}</a></div></dd></dl>')


def page_html(title: str, guide: Guide | None, language: str) -> str:
    text = page.page_text(language)["guide"]
    if guide is None:
        pieces = [f'<p class="leer">{e(text["empty"])}</p>']
    else:
        pieces = []
        if guide.opening:
            pieces.append(f'<div class="block"><h2>{e(text["opening"])}</h2>'
                          f'<p class="sagen">{e(guide.opening)}</p></div>')
        pieces.append(f'<h2>{e(text["questions"])}</h2>')
        pieces += [f'<div class="frage"><span class="nummer">{n}</span><p>{e(q)}</p></div>'
                   for n, q in enumerate(guide.questions, 1)]
        if guide.closing:
            pieces.append(f'<div class="block"><h2>{e(text["closing"])}</h2>'
                          f'<p class="sagen">{e(guide.closing)}</p></div>')
    body = (f"<h1>{e(title)}</h1>\n" + "\n".join(pieces)
            + f'\n<a class="zurueck" href="./">{e(text["back"])}</a>')
    css = (page._tokens_css() + page.static_text("look-b-base.css") + page.display_face_css() + page.look_dark_css()
           + (page.PACKAGE / "look-guide.css").read_text(encoding="utf-8"))
    return page._shell(text["title"].format(title=title), css, body, "", language)
