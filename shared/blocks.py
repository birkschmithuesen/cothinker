# CoThinker — shared/blocks.py: old names of the plugin contract (stdlib only)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Old names of the plugin contract (ADR 0038 §Naming). The code lives in
`shared.kernel`; every name read from here warns with CoThinkerRenameWarning.
Removed by its own pull request once the removal condition in ADR 0038 holds."""
from __future__ import annotations
import sys
import warnings


class CoThinkerRenameWarning(DeprecationWarning):
    """A name from before the ADR 0038 rename was used."""


# A DeprecationWarning is hidden by default outside __main__, so an instance
# still on the old names would never see the rename. Show this one once per
# location, unless the caller chose their own filters (-W, PYTHONWARNINGS).
if not sys.warnoptions:
    warnings.filterwarnings("default", category=CoThinkerRenameWarning)


def renamed(old: str, new: str, stacklevel: int = 3) -> None:
    warnings.warn(f"{old} is now {new} (ADR 0038)", CoThinkerRenameWarning, stacklevel=stacklevel)


_NEW = {"BlockHost": "Kernel", "Block": "Plugin", "BlockContext": "PluginContext",
        "BlockError": "PluginError", "BLOCK_API_VERSION": "PLUGIN_API_VERSION"}


def __getattr__(name: str):
    if name.startswith("__"):
        raise AttributeError(f"module 'shared.blocks' has no attribute {name!r}")
    from shared import kernel
    new = _NEW.get(name, name)
    if not hasattr(kernel, new):
        raise AttributeError(f"module 'shared.blocks' has no attribute {name!r}")
    renamed(f"shared.blocks.{name}", f"shared.kernel.{new}")
    return getattr(kernel, new)
