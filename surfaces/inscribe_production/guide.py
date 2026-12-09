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
from typing import Mapping

from . import page
from .progress import Guide

e = html.escape


def _parts(guide: Guide, text: Mapping[str, str], bold: bool) -> list[str]:
    def head(key: str) -> str:
        return f"**{text[key]}**" if bold else text[key]
    parts = []
    if guide.opening:
        parts.append(f"{head('opening')}\n{guide.opening}")
    parts.append("\n".join([head("questions"),
                            *(f"{n}. {q}" for n, q in enumerate(guide.questions, 1))]))
    if guide.closing:
        parts.append(f"{head('closing')}\n{guide.closing}")
    return parts


def chat_text(guide: Guide, language: str) -> str:
    text = page.page_text(language)["guide"]
    return "\n\n".join([text["chat_head"], *_parts(guide, text, bold=True)])


def plain_text(guide: Guide, language: str) -> str:
    return "\n\n".join(_parts(guide, page.page_text(language)["guide"], bold=False))


def workbench_block(guide: Guide, language: str) -> str:
    """The Workbench's guide entry. The byte-pinned interview effect fills its
    in-recording guide panel from the first `pre.leitfaden` of the page;
    `href="guide"` resolves against /g/<token>/ to the guide page."""
    text = page.page_text(language)["workbench"]
    return (f'<dl class="wb-guide"><dt>{e(text["guide_label"])}</dt>'
            f'<dd><pre class="leitfaden">{e(plain_text(guide, language))}</pre>'
            f'<p class="zeit"><a href="guide">{e(text["guide_link"])}</a></p></dd></dl>')


def page_html(title: str, guide: Guide | None, language: str) -> str:
    text = page.page_text(language)["guide"]
    if guide is None:
        content = f'<p class="guide-empty">{e(text["empty"])}</p>'
    else:
        content = ""
        if guide.opening:
            content += (f'<section class="guide-opening"><h2>{e(text["opening"])}</h2>'
                        f'<p>{e(guide.opening)}</p></section>')
        content += (f'<h2>{e(text["questions"])}</h2><ol class="guide-questions">'
                    + "".join(f"<li>{e(q)}</li>" for q in guide.questions) + "</ol>")
        if guide.closing:
            content += (f'<section class="guide-closing"><h2>{e(text["closing"])}</h2>'
                        f'<p>{e(guide.closing)}</p></section>')
    body = (f'<main class="guide"><h1>{e(title)}</h1>{content}'
            f'<p><a class="guide-back" href="./">{e(text["back"])}</a></p></main>')
    css = page._tokens_css() + page.static_text("look-b-base.css") + page.look_dark_css()
    return page._shell(text["title"].format(title=title), css, body, "", language)
