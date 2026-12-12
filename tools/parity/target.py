# tools/parity/target.py
"""What a parity target is (design section 7.1). Targets drive one build; extractors map its
raw DOM probes and frames onto the matrix vocabulary."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Protocol, Sequence


@dataclass(frozen=True)
class SurfaceView:
    surface: str
    variant: str
    source: str          # "dom" | "wire" | "poll"


@dataclass
class RawCapture:
    view: SurfaceView
    dom: Mapping | None
    frames: tuple        # ({"dir": "s2c"|"c2s"|"poll", "json": {...}}, ...) since the previous capture
    png: Path | None
    settle_ok: bool


class UnsupportedAction(Exception):
    """The target cannot perform this step kind (recorded, never fatal)."""


class StepFailed(Exception):
    """The step was attempted and did not reach its effect (recorded as failed)."""


class Extractor(Protocol):
    def facts(self, cap: RawCapture, doc: dict) -> dict: ...
    def events(self, cap: RawCapture, doc: dict) -> list: ...


class Target(Protocol):
    name: str
    extractor: Extractor

    def available(self) -> str | None: ...
    def start(self, scenario, out: Path) -> None: ...
    def views(self) -> Sequence[SurfaceView]: ...
    def act(self, step) -> None: ...
    def settle(self) -> bool: ...
    def capture(self, step_id: str, png_dir: Path) -> Sequence[RawCapture]: ...
    def stop(self) -> None: ...
