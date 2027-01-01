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
        return importlib.import_module(new)
    def exec_module(self, module):
        sys.modules[module.__spec__.name if module.__spec__ else module.__name__] = module

sys.meta_path.insert(0, _Alias())
