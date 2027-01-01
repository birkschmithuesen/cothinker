# CoThinker — plugins/: the working units the kernel runs
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Plugins (ADR 0008, ADR 0038): each one its own `plugins.<id>` package,
implementing the `Plugin` contract of `shared/kernel.py`. A plugin may import
`shared/` and its own package, nothing else under `plugins/`."""
