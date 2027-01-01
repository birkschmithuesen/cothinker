# CoThinker — tests/test_rename_aliases.py: old names keep working and warn (ADR 0038)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
import pytest

import shared.blocks
import shared.kernel
from shared.blocks import CoThinkerRenameWarning, _NEW


@pytest.mark.parametrize("old,new", sorted(_NEW.items()))
def test_old_kernel_names_are_the_same_objects_and_warn(old, new):
    with pytest.warns(CoThinkerRenameWarning,
                      match=rf"shared\.blocks\.{old} is now shared\.kernel\.{new}"):
        obj = getattr(shared.blocks, old)
    assert obj is getattr(shared.kernel, new)


def test_from_import_of_an_old_name_warns():
    with pytest.warns(CoThinkerRenameWarning):
        from shared.blocks import BlockHost
    assert BlockHost is shared.kernel.Kernel


def test_rename_warning_is_a_deprecation_warning():
    assert issubclass(CoThinkerRenameWarning, DeprecationWarning)


def test_unknown_old_name_raises_attribute_error():
    with pytest.raises(AttributeError):
        shared.blocks.NoSuchThing
