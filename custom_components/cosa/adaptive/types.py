"""Immutable UTC records; unknown values stay unknown."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Sample:
    timestamp: float
    indoor: float | None
    outdoor: float | None
    target: float | None
    heat: bool | None
    connected: bool | None
    mode: str | None
    profile: str | None
    window: str
    regime: tuple
    flags: tuple[str, ...] = ()

    @property
    def usable(self):
        return (self.indoor is not None and self.outdoor is not None
                and self.heat is not None and self.connected is True
                and self.mode in ('manual', 'auto', 'schedule')
                and self.profile in ('home', 'sleep', 'away', 'custom')
                and self.window != 'open' and not any(
                    flag in self.flags for flag in ('target_conflict', 'settings_conflict', 'cooling')))


@dataclass(frozen=True)
class Window:
    timestamp: float
    indoor: float
    outdoor: float
    heat: float
    coverage: float
    regime: tuple


@dataclass(frozen=True)
class Model:
    a: float
    b: float
    c: float
    tau: float = 0.0
    mae30: float | None = None
    mae60: float | None = None
    baseline30: float | None = None
    baseline60: float | None = None
    n30: int = 0
    n60: int = 0
    days: int = 0
    cycles: int = 0
    outdoor_min: float = 0.0
    outdoor_max: float = 0.0
    ready: bool = False
    kind: str = "rc"
    constrained: bool = False
