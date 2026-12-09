# CoThinker — surfaces/guest_view/__init__.py: package marker (issue #111)
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The guest view surface package; see `app.py` (issue #111, #381)."""
from __future__ import annotations

from .app import GuestViewSurface, create_router, make_surface

__all__ = ["GuestViewSurface", "create_router", "make_surface"]
