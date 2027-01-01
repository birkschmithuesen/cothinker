# tools/parity/targets_dir.py
"""Finding targets. Built-in targets are the port's; the original targets live in a target
directory that must be named explicitly (--targets PATH or PARITY_TARGETS_PATH). There is no
default location (safety rule N3): without a path, the original simply is not available.

The directory's contract is unchanged: a file `parity_plugin.py` with a `TARGETS` dict.
The old names --plugin and PARITY_PLUGIN_PATH still work and warn (ADR 0038)."""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import os
import sys
from pathlib import Path

ENV = "PARITY_TARGETS_PATH"
OLD_ENV = "PARITY_PLUGIN_PATH"
BUILTIN = {"port": "tools.parity.targets.port:PortTarget",
           "port-production": "tools.parity.targets.port_production:PortProductionTarget",
           "port-quote-wall": "tools.parity.targets.port_quote_wall:PortQuoteWallTarget"}


def targets_dir(given: str | None) -> Path | None:
    raw = given or os.environ.get(ENV) or ""
    if not raw and os.environ.get(OLD_ENV):
        raw = os.environ[OLD_ENV]
        print(f"parity: {OLD_ENV} is deprecated, use {ENV} (ADR 0038)", file=sys.stderr)
    return Path(raw) if raw else None


def load_targets(directory: Path) -> dict:
    file = Path(directory) / "parity_plugin.py"
    if not file.is_file():
        return {}
    name = "parity_plugin_" + hashlib.sha256(str(file.resolve()).encode()).hexdigest()[:8]
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return dict(getattr(module, "TARGETS", {}))


def resolve(name: str, given: str | None):
    if name in BUILTIN:
        mod, _, attr = BUILTIN[name].partition(":")
        return getattr(importlib.import_module(mod), attr), None
    directory = targets_dir(given)
    found = load_targets(directory) if directory else {}
    if name not in found:
        return None, "target not found"
    return found[name], None
