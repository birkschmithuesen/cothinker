"""Generate `openapi.json` and `asyncapi.yaml` from the same Pydantic
models and FastAPI app (ADR 0019 point 1): request/answer in OpenAPI,
the SSE push channel in AsyncAPI, nothing written twice.

    python3 -m surfaces.contract.generate_spec [--check]

`--check` compares the generated documents against the committed files and
exits 1 on drift, without writing anything -- the CI drift test.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

import yaml
from pydantic.json_schema import models_json_schema

from surfaces.contract.app import create_app
from surfaces.contract.models import UserAction, ViewIntent, WallStateSnapshot

HERE = Path(__file__).resolve().parent
OPENAPI_PATH = HERE / "openapi.json"
ASYNCAPI_PATH = HERE / "asyncapi.yaml"
QUOTE_WALL_OPENAPI_PATH = HERE / "quote-wall.openapi.json"

ASYNCAPI_VERSION = "3.0.0"
CONTRACT_VERSION = "0.1.0"


# Served by the External Display, not by the contract app: added as components only.
EXTRA_MODELS = (WallStateSnapshot,)


def generate_openapi() -> dict:
    """The OpenAPI document for the snapshot and user-action endpoints, plus the wall
    snapshot's models as components (ADR 0019 point 1)."""
    app = create_app(player=None)
    doc = copy.deepcopy(app.openapi())
    _, extra = models_json_schema([(m, "validation") for m in EXTRA_MODELS],
                                  ref_template="#/components/schemas/{model}")
    doc.setdefault("components", {}).setdefault("schemas", {}).update(extra.get("$defs", {}))
    return doc


def generate_asyncapi() -> dict:
    """The AsyncAPI 3.0 document for the `/events` SSE push channel.

    OpenAPI has no first-class notion of a push channel (ADR 0019
    consequences); AsyncAPI 3.0's `channels`/`operations`/`messages` model
    it directly. The `ViewIntent` schema is reused unchanged from the
    OpenAPI components -- one schema, not written twice.
    """
    from pydantic import TypeAdapter

    view_intent_schema = TypeAdapter(ViewIntent).json_schema(
        ref_template="#/components/schemas/{model}"
    )
    defs = view_intent_schema.pop("$defs", {})
    schemas = dict(defs)
    schemas["ViewIntent"] = view_intent_schema

    return {
        "asyncapi": ASYNCAPI_VERSION,
        "info": {
            "title": "CoThinker surface contract -- push channel",
            "version": CONTRACT_VERSION,
            "description": "View intents pushed by the surface contract's "
            "fixture-mode server over server-sent events (ADR 0019, ADR 0006).",
        },
        "channels": {
            "viewIntents": {
                "address": "/events",
                "messages": {
                    "viewIntent": {"$ref": "#/components/messages/viewIntent"},
                },
            },
        },
        "operations": {
            "sendViewIntent": {
                "action": "send",
                "channel": {"$ref": "#/channels/viewIntents"},
                "summary": "The server sends one view intent per SSE event.",
                "messages": [{"$ref": "#/channels/viewIntents/messages/viewIntent"}],
            },
        },
        "components": {
            "messages": {
                "viewIntent": {
                    "name": "viewIntent",
                    "title": "View intent",
                    "payload": {"$ref": "#/components/schemas/ViewIntent"},
                },
            },
            "schemas": schemas,
        },
    }


def generate_quote_wall_openapi() -> dict:
    """The quote wall's routes (issue #380) in one document. Built from the
    real routers over do-nothing stand-ins; `/station/actions` is declared
    here with the host's exact signature because surfaces may not import the
    host (`gateway/quote_wall_host.py`)."""
    from fastapi import FastAPI

    from surfaces.quote_wall.curation import create_curation_router
    from surfaces.quote_wall.feed import create_feed_router
    from surfaces.quote_wall.upload import create_upload_router

    class _NoSink:
        def known(self, cid):
            return False

        def put_chunk(self, cid, seq, pcm):
            return False

        def complete(self, cid, count):
            return []

    doc = FastAPI(
        title="CoThinker quote wall",
        version=CONTRACT_VERSION,
        description="Station, upload, curation and feed routes of the quote wall host (issue #380). "
        "Live audio: WebSocket `/station/audio?contribution=<id>`, each binary message a 4-byte "
        "big-endian chunk number followed by at most 32000 bytes of s16le mono 16 kHz PCM; the "
        "server answers `{\"type\": \"ack\", \"seq\": n}`. State and push: `/snapshot` and `/events` "
        "of `openapi.json` / `asyncapi.yaml` (field `quote_wall`, intent kind `quote_wall`).")

    @doc.post("/station/actions", status_code=202, tags=["station"],
              responses={409: {"description": "paused: speaking-time budget used up, or the instance closed"},
                         422: {"description": "not a station action"}})
    def station_actions(action: UserAction) -> dict:
        """A station tap: `ChooseAction` (`station:question`), `EditAction` (`station:crew`),
        `TapAction` (`station:record` with `{"op": "start"|"stop"}`, `station:next`)."""
        return {"accepted": True}

    doc.include_router(create_upload_router(_NoSink()))
    doc.include_router(create_curation_router(list_items=list, set_active=lambda item_id, active: None,
                                              password=None))
    doc.include_router(create_feed_router(None), prefix="/feed")
    return copy.deepcopy(doc.openapi())


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def write_specs() -> None:
    _write(OPENAPI_PATH, json.dumps(generate_openapi(), indent=2, sort_keys=True) + "\n")
    _write(ASYNCAPI_PATH, yaml.safe_dump(generate_asyncapi(), sort_keys=False))
    _write(QUOTE_WALL_OPENAPI_PATH, json.dumps(generate_quote_wall_openapi(), indent=2, sort_keys=True) + "\n")


def check_specs() -> list[str]:
    """Field names of every document that drifted; empty when none did."""
    drifted = []
    expected_openapi = json.dumps(generate_openapi(), indent=2, sort_keys=True) + "\n"
    if not OPENAPI_PATH.exists() or OPENAPI_PATH.read_text(encoding="utf-8") != expected_openapi:
        drifted.append("openapi.json")
    expected_asyncapi = yaml.safe_dump(generate_asyncapi(), sort_keys=False)
    if not ASYNCAPI_PATH.exists() or ASYNCAPI_PATH.read_text(encoding="utf-8") != expected_asyncapi:
        drifted.append("asyncapi.yaml")
    expected_quote_wall = json.dumps(generate_quote_wall_openapi(), indent=2, sort_keys=True) + "\n"
    if (not QUOTE_WALL_OPENAPI_PATH.exists()
            or QUOTE_WALL_OPENAPI_PATH.read_text(encoding="utf-8") != expected_quote_wall):
        drifted.append("quote-wall.openapi.json")
    return drifted


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    if args.check:
        drifted = check_specs()
        if drifted:
            print(f"drift in: {', '.join(drifted)} -- run "
                  "`python3 -m surfaces.contract.generate_spec` to regenerate",
                  file=sys.stderr)
            return 1
        return 0

    write_specs()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
