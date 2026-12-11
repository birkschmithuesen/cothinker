# CoThinker — surfaces/guest_view/__main__.py: the guest view on its own, from a fixture (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python -m surfaces.guest_view --fixture FILE [--phase ID] [--language L] [--port N]"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import fixture
from .app import create_router

REPO = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="surfaces.guest_view")
    ap.add_argument("--fixture", type=Path, required=True)
    ap.add_argument("--phase")
    ap.add_argument("--language")
    ap.add_argument("--instance", type=Path, default=REPO / "instances" / "example-workshop")
    ap.add_argument("--icons", type=Path)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8790)
    args = ap.parse_args(argv)
    import uvicorn
    from fastapi import FastAPI

    source, poster_source = fixture.load(args.fixture, args.phase)
    language = args.language or json.loads(args.fixture.read_text(encoding="utf-8")).get("language") or "en"
    app = FastAPI()
    app.include_router(create_router(source, instance_root=args.instance, language=language,
                                     poster_source=poster_source, icon_dir=args.icons))
    print(f"guest_view: http://{args.host}:{args.port}/", flush=True)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
