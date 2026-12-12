# tools/parity/plugins.py
"""Finding targets. Built-in targets are the port's; the original targets live in a plugin
directory that must be named explicitly (--plugin PATH or PARITY_PLUGIN_PATH). There is no
default location (safety rule N3): without a path, the original simply is not available."""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import os
from pathlib import Path

ENV = "PARITY_PLUGIN_PATH"
BUILTIN = {"port": "tools.parity.targets.port:PortTarget",
           "port-production": "tools.parity.targets.port_production:PortProductionTarget",
           "port-quote-wall": "tools.parity.targets.port_quote_wall:PortQuoteWallTarget"}


def plugin_dir(given: str | None) -> Path | None:
    raw = given or os.environ.get(ENV) or ""
    return Path(raw) if raw else None


def load_plugin(directory: Path) -> dict:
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
    directory = plugin_dir(given)
    found = load_plugin(directory) if directory else {}
    if name not in found:
        return None, "plugin not found"
    return found[name], None
