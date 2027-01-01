# CoThinker — interview-questions: long-format selection into a choice list
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Builds the `offer_choices` payload (consumed by `plugins/choice_list`,
issue #86) for the long format's question list -- ported from the
archive's `auswahl.fragen_liste`/`_cluster`: questions grouped by term, in
the terms' order of first appearance, then any question with no term
under one heading at the end.

The archive's `fragen_liste` also carries a decided/open state
(`zustand`) and a counter of those states; that state now lives in
`choice_list`'s own list (`choice_list/views.py`'s `counter`), so it is
not ported again here -- this module only builds the group/heading shape
the one-time offer needs.
"""
from __future__ import annotations

from typing import Mapping, Optional, Sequence

OTHER_HEADING = "Other"


def build_choice_groups(questions: Sequence[Mapping]) -> list:
    """`[{"heading", "items": [{"id", "text"}, ...]}, ...]`, questions
    grouped by `term` in the order each term first appears; a question
    with no term goes last, under `OTHER_HEADING`."""
    order: list[str] = []
    by_term: dict[str, list] = {}
    other: list = []
    for q in questions:
        term = q.get("term")
        if term:
            if term not in by_term:
                by_term[term] = []
                order.append(term)
            by_term[term].append(q)
        else:
            other.append(q)
    groups = [{"heading": term, "items": [{"id": q["id"], "text": q["text"]} for q in by_term[term]]}
             for term in order]
    if other:
        groups.append({"heading": OTHER_HEADING, "items": [{"id": q["id"], "text": q["text"]} for q in other]})
    return groups


def build_choice_payload(list_id: str, title: str, questions: Sequence[Mapping], *,
                         allow_edit: bool = True, done_label: str = "Done") -> dict:
    """The full `offer_choices` payload -- `block_output {"offer_choices":
    <this>}` is what `choice_list` consumes."""
    return {
        "list_id": list_id,
        "title": title,
        "groups": build_choice_groups(questions),
        "allow_edit": allow_edit,
        "done_label": done_label,
    }
