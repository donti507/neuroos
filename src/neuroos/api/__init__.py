"""neuroos.api: Stable Python backend API contracts and versioned FastAPI REST service."""

from __future__ import annotations

from typing import Any

from neuroos.api.contracts import NeuroOSBackend, SimulationRequest

__all__ = ["NeuroOSBackend", "SimulationRequest", "create_app"]


def __getattr__(name: str) -> Any:
    if name == "create_app":
        from neuroos.api.app import create_app

        return create_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
