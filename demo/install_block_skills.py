#!/usr/bin/env python3
# CoThinker — demo/install_block_skills.py: block skills into the call profile
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Copies every enabled block's `profile/skills/*` into a call-lane profile
(ADR 0037 rule 2). `demo.sh start` runs it, so nobody copies a skill by hand.

    install_block_skills.py --repo DIR --profile DIR (--template NAME | --template-file PATH)

A manifest (`skills/.kit-installed`) remembers what the kit put there, so a
skill of a block the template no longer enables is removed again while skills
made by hand are left alone.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

MANIFEST = ".kit-installed"


def block_skill_dirs(repo: Path, block_ids) -> dict:
    """skill name -> source directory, over the enabled blocks."""
    found = {}
    for bid in block_ids:
        root = repo / "plugins" / bid.replace("-", "_") / "profile" / "skills"
        if not root.is_dir():
            continue
        for d in sorted(p for p in root.iterdir() if p.is_dir()):
            found[d.name] = d
    return found


def install(repo: Path, template_path: Path, profile: Path) -> list:
    sys.path.insert(0, str(repo))
    from shared.templates import load_template
    template = load_template(template_path)
    skills = block_skill_dirs(repo, [b.id for b in template.blocks])
    target = profile / "skills"
    target.mkdir(parents=True, exist_ok=True)
    manifest = target / MANIFEST
    old = manifest.read_text().split() if manifest.is_file() else []
    for name in old:
        if name not in skills and "/" not in name and name != "..":
            shutil.rmtree(target / name, ignore_errors=True)
    for name, src in skills.items():
        shutil.rmtree(target / name, ignore_errors=True)
        shutil.copytree(src, target / name)
    manifest.write_text("".join(n + "\n" for n in sorted(skills)))
    return sorted(skills)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--profile", required=True, type=Path)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--template", help="template name, empty = reflect")
    g.add_argument("--template-file", type=Path)
    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    if args.template_file:
        path = args.template_file
    else:
        sys.path.insert(0, str(repo))
        from gateway.block_host_wiring import template_path_for
        path = template_path_for(args.template)
    names = install(repo, path, args.profile)
    print("block skills installed: " + (", ".join(names) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
