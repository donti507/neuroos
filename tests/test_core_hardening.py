"""Tests for core-hardening: NEUROOS_EXPERIMENTAL gating, module tiers, and docs."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from neuroos.api.app import create_app


@pytest.mark.slow
def test_experimental_routes_return_404_when_disabled(
    monkeypatch: pytest.MonkeyPatch, references_dir: Path, tmp_path: Path
) -> None:
    monkeypatch.delenv("NEUROOS_EXPERIMENTAL", raising=False)
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        if health.status_code != 200:
            raise RuntimeError(f"Expected /health 200, got {health.status_code}")
        h_json = health.json()
        if h_json["experimental_enabled"] is not False:
            raise AssertionError("experimental_enabled must default to False")

        # CORE route works
        ds = client.get("/api/v1/datasets")
        if ds.status_code != 200:
            raise RuntimeError(f"Expected /datasets 200, got {ds.status_code}")

        # All EXPERIMENTAL prefixes must return 404
        experimental_gets = [
            "/api/v1/whole-brain/stats",
            "/api/v1/ai/providers",
            "/api/v1/multispecies/datasets",
            "/api/v1/compute/monitor",
            "/api/v1/lab/extensions",
            "/api/v1/benchmarks/competitors",
        ]
        for path in experimental_gets:
            resp = client.get(path)
            if resp.status_code != 404:
                raise RuntimeError(f"Expected 404 for disabled experimental route {path}, got {resp.status_code}")

        biophys = client.post("/api/v1/biophys/estimate", json={"n_neurons": 10})
        if biophys.status_code != 404:
            raise RuntimeError(f"Expected 404 for disabled /biophys/estimate, got {biophys.status_code}")


@pytest.mark.slow
def test_experimental_routes_carry_experimental_status_when_enabled(
    monkeypatch: pytest.MonkeyPatch, references_dir: Path, tmp_path: Path
) -> None:
    monkeypatch.setenv("NEUROOS_EXPERIMENTAL", "1")
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/v1/health").json()
        if health["experimental_enabled"] is not True:
            raise RuntimeError("experimental_enabled must be True when NEUROOS_EXPERIMENTAL=1")

        for path in [
            "/api/v1/ai/providers",
            "/api/v1/multispecies/datasets",
            "/api/v1/compute/monitor",
            "/api/v1/lab/extensions",
            "/api/v1/benchmarks/competitors",
        ]:
            resp = client.get(path)
            if resp.status_code != 200:
                raise RuntimeError(f"Expected 200 for {path}, got {resp.status_code}")
            body = resp.json()
            items = body if isinstance(body, list) else [body]
            for item in items:
                if isinstance(item, dict) and (
                    item.get("experimental_status") != "EXPERIMENTAL"
                    or item.get("epistemic_status") != "EXPERIMENTAL"
                ):
                    raise RuntimeError(f"Missing EXPERIMENTAL status tag on {path}: {item}")


def test_core_hardening_docs_and_agents_present() -> None:
    for rel in ["AGENTS.md", "docs/STATUS.md", "README.md"]:
        if not Path(rel).is_file():
            raise FileNotFoundError(f"Missing required hardening file: {rel}")
    status_text = Path("docs/STATUS.md").read_text(encoding="utf-8")
    if "CONFIRMATORY" in status_text:
        raise ValueError("docs/STATUS.md must not use CONFIRMATORY status label")


def test_ring_geometry_ripser_unavailable_status(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    import numpy as np
    from neuroos.causal.mechanisms import ring_geometry_metrics

    monkeypatch.setitem(sys.modules, "ripser", None)
    phi = np.linspace(0, 2 * np.pi, 32, endpoint=False)
    circle = np.column_stack([np.cos(phi), np.sin(phi), np.zeros_like(phi)])
    geom = ring_geometry_metrics(circle)
    if geom["h1_top"] is not None:
        raise RuntimeError(f"Expected h1_top=None when ripser unavailable, got {geom['h1_top']}")
    if geom["h1_pass"] is not None:
        raise RuntimeError(f"Expected h1_pass=None when ripser unavailable, got {geom['h1_pass']}")
    if not str(geom.get("h1_status", "")).startswith("UNAVAILABLE:"):
        raise RuntimeError(f"Expected h1_status='UNAVAILABLE: ...', got {geom.get('h1_status')}")
