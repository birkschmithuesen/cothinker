"""`--config-from-env`: an `OperatorBackend` that adds the deployment's
configuration report (`OperatorStatus.config`) to another backend's status.

The report is computed once, at start, from the process environment by
`shared.stack_config.config_groups` -- per group a state and the NAMES of
missing variables. No value of any variable is kept on this object or ever
reaches a response.
"""
from __future__ import annotations

from typing import Mapping

from shared.stack_config import config_groups
from surfaces.operator.backend import OperatorBackend
from surfaces.operator.models import ConfigGroup, OperatorStatus, Project


class ConfigReportingBackend:
    def __init__(self, inner: OperatorBackend, environ: Mapping[str, str]) -> None:
        self._inner = inner
        self._config = [ConfigGroup.model_validate(g) for g in config_groups(environ)]

    def _with_config(self, status: OperatorStatus) -> OperatorStatus:
        return status.model_copy(update={"config": list(self._config)})

    def status(self) -> OperatorStatus:
        return self._with_config(self._inner.status())

    def projects(self) -> list[Project]:
        return self._inner.projects()

    def start(self, project_id: str, title: str) -> OperatorStatus:
        return self._with_config(self._inner.start(project_id, title))

    def stop(self, confirm: bool, force: bool = False) -> OperatorStatus:
        return self._with_config(self._inner.stop(confirm, force))

    def set_project(self, project_id: str) -> OperatorStatus:
        return self._with_config(self._inner.set_project(project_id))

    async def run(self) -> None:
        await self._inner.run()
