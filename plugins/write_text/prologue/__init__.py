# CoThinker — plugins/write_text/prologue: the one-day prologue's writing run
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""The prologue of the one-day format, ported as it last ran: input collection, premise step,
the orchestrated writing run with its time budget, the fast path, the editor round and the
scene driver. Pure sequencers (`prologue_run`, `prologue_run_profiles`, `prologue_orchestrator`'s
`CodeOrchestratedRun`, `prologue_fast`'s `FastRun`) return effects; `scene.SceneHook` performs them."""
