#!/usr/bin/env python3
# CoThinker — AsyncAPI copy for the static docs page
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Write a copy of an AsyncAPI file that the static docs page can render.

The generated `asyncapi.yaml` files carry OpenAPI-style `discriminator`
objects (`{propertyName, mapping}`); the AsyncAPI parser in the page wants a
plain string. This turns each object into its `propertyName` (or drops it if
there is none). Only the copy for the page changes; the committed file is
the source of truth and is published unchanged next to the page.

    python3 scripts/asyncapi_for_docs.py <in.yaml> <out.yaml>
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml


def for_docs(node):
    if isinstance(node, dict):
        out = {}
        for key, value in node.items():
            if key == "discriminator" and isinstance(value, dict):
                if isinstance(value.get("propertyName"), str):
                    out[key] = value["propertyName"]
                continue
            out[key] = for_docs(value)
        return out
    if isinstance(node, list):
        return [for_docs(item) for item in node]
    return node


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    source, target = Path(argv[1]), Path(argv[2])
    target.write_text(yaml.safe_dump(for_docs(yaml.safe_load(source.read_text())), sort_keys=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
