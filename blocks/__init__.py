# CoThinker — blocks/: compatibility alias for plugins/ (ADR 0038)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Compatibility alias (ADR 0038 §Naming): `blocks.<x>` is `plugins.<x>`.
Removed by its own PR once the removal condition in ADR 0038 holds."""
import importlib, importlib.abc, importlib.util, sys, warnings
from shared.blocks import CoThinkerRenameWarning

class _Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        if name.startswith("blocks."):
            return importlib.util.spec_from_loader(name, self)
        return None
    def create_module(self, spec):
        new = "plugins." + spec.name[len("blocks."):]
        warnings.warn(f"{spec.name} is now {new} (ADR 0038)", CoThinkerRenameWarning, stacklevel=3)
        module = importlib.import_module(new)
        # The import machinery overwrites module.__spec__ with the alias spec
        # after create_module; keep the real one to put it back in exec_module.
        spec.loader_state = module.__spec__
        return module
    def exec_module(self, module):
        module.__spec__ = module.__spec__.loader_state

sys.meta_path.insert(0, _Alias())
