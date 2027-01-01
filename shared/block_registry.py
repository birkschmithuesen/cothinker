# CoThinker — shared/block_registry.py: old name of shared/plugin_registry.py
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Old name of `shared.plugin_registry` (ADR 0038 §Naming). Every name read
from here warns with CoThinkerRenameWarning and forwards to the new module."""
from __future__ import annotations

from shared.blocks import renamed

_NEW = {"load_block": "load_plugin"}


def __getattr__(name: str):
    from shared import plugin_registry
    new = _NEW.get(name, name)
    if name.startswith("__") or not hasattr(plugin_registry, new):
        raise AttributeError(f"module 'shared.block_registry' has no attribute {name!r}")
    renamed(f"shared.block_registry.{name}", f"shared.plugin_registry.{new}")
    return getattr(plugin_registry, new)
