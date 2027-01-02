#!/usr/bin/env python3
# CoThinker — shared/plugin_registry.py: plugin discovery by package name
# Copyright (C) 2026 Birk Schmithuesen
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License, version 3.
# It is provided WITHOUT ANY WARRANTY. See LICENSE.
"""Plugin id `x-y` lives in package `<PACKAGE>.x_y`, which exposes
`make_plugin() -> Plugin` (issue #28). No list to maintain: adding a plugin
is adding a package. The old factory name `make_block` still works and warns."""
from __future__ import annotations

import importlib
from typing import Callable, Mapping

from shared.blocks import renamed
from shared.kernel import Plugin, PluginError

PACKAGE = "plugins"


def package_name(plugin_id: str) -> str:
    return f"{PACKAGE}." + plugin_id.replace("-", "_")


def load_plugin(plugin_id: str) -> Plugin:
    name = package_name(plugin_id)
    try:
        mod = importlib.import_module(name)
    except ModuleNotFoundError as e:
        if e.name in (name, PACKAGE):
            raise PluginError(f"no block registered for {plugin_id!r}") from e
        raise
    factory = "make_plugin"
    make = getattr(mod, factory, None)
    if make is None:
        factory = "make_block"
        make = getattr(mod, factory, None)
        if make is not None:
            renamed(f"{name}.make_block", f"{name}.make_plugin")
    if make is None:
        raise PluginError(f"{name} has no make_plugin()")
    plugin = make()
    if plugin.id != plugin_id:
        raise PluginError(f"{name}.{factory}() returned plugin {plugin.id!r}, expected {plugin_id!r}")
    return plugin


def load_from(factories: Mapping[str, Callable[[], Plugin]]) -> Callable[[str], Plugin]:
    """A `load` over explicit factories, for a host that builds only some
    plugins (tests, `gateway.consumer.open_minutes`). Unlike `load_plugin` it
    does not check the plugin's id: the caller chose the factory."""
    def load(plugin_id: str) -> Plugin:
        factory = factories.get(plugin_id)
        if factory is None:
            raise PluginError(f"no block registered for {plugin_id!r}")
        return factory()
    return load
