# CoThinker — surfaces/feedback_recorder/__main__.py (issue #381)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""python -m surfaces.feedback_recorder --run DIR [--port N] [--host H]

The room token comes from COTHINKER_FEEDBACK_TOKEN (else random, then printed); the secret
for the table tokens from COTHINKER_WORKSHOP_SECRET. Neither is logged when it came from the
environment."""
from __future__ import annotations

import argparse
import os
import secrets
import sys
from pathlib import Path

from fastapi import FastAPI

from .app import create_router

TOKEN_ENV = "COTHINKER_FEEDBACK_TOKEN"  # pragma: allowlist secret
SECRET_ENV = "COTHINKER_WORKSHOP_SECRET"  # pragma: allowlist secret


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="surfaces.feedback_recorder")
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args(argv)
    if not args.run.is_dir():
        print(f"feedback_recorder: no run directory {args.run}", file=sys.stderr)
        return 2
    env_token = os.environ.get(TOKEN_ENV, "")
    token = env_token or secrets.token_urlsafe(16)
    base = f"http://{args.host}:{args.port}/feedback/"
    print(f"feedback_recorder: {base}" + ("" if env_token else f"?t={token}"), flush=True)
    import uvicorn
    app = FastAPI()
    app.include_router(create_router(args.run, token=token, secret=os.environ.get(SECRET_ENV, "")))
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
