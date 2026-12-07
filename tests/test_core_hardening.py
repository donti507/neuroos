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


def test_simresult_readout_flag_distinct_from_chessfly_bump_lost(references_dir: Path) -> None:
    import numpy as np
    from neuroos.core.adapters import ChessFlyZipAdapter
    from neuroos.twin.simulator import simulate_hold

    adapter = ChessFlyZipAdapter(references_dir)
    g = adapter.load_graph("fafb")
    p = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    W_eff = g.signed_normalized_matrix() * np.exp(p.g)[:, None]
    theta = np.linspace(-np.pi, np.pi, 8, endpoint=False)
    res = simulate_hold(W_eff, g.family_masks(), p, theta, steps=40)
    if res.readout_amp_ratio_flag is None or res.readout_amp_ratio_flag.shape != (8,):
        raise RuntimeError("SimResult.readout_amp_ratio_flag must be populated by simulate_hold")
    if res.bump_lost_mask is not None:
        raise RuntimeError("SimResult.bump_lost_mask must be None unless computed via bump_lost_vs_settled_ring")


def test_parity_gate_fails_on_bump_lost_mismatch(references_dir: Path, tmp_path: Path) -> None:
    import json
    import shutil
    from neuroos.core.adapters import ChessFlyZipAdapter
    from neuroos.reproduce.manifest import verify_reference_parity

    # Copy minimal ConnectomeTwin web/data JSONs to tmp_path and inject a mismatched bump_lost
    ct_data = references_dir / "connectometwin" / "connectometwin" / "web" / "data"
    tmp_ct = tmp_path / "connectometwin" / "connectometwin" / "web" / "data"
    tmp_ct.mkdir(parents=True)
    for fn in ["reference.json", "maps.json", "fafb.json", "mcns.json", "banc.json", "hemibrain.json", "fafb_buhmann.json", "fafb_unfiltered.json", "mcns_neuprint.json"]:
        shutil.copy2(ct_data / fn, tmp_ct / fn)

    ref_path = tmp_ct / "reference.json"
    ref_obj = json.loads(ref_path.read_text(encoding="utf-8"))
    # Inject impossible bump_lost=1.0 on mcns|clean (settled ring does not lose bump)
    ref_obj["own"]["mcns|clean"]["bump_lost"] = 1.0
    ref_path.write_text(json.dumps(ref_obj), encoding="utf-8")

    with pytest.raises(Exception):
        verify_reference_parity(ChessFlyZipAdapter(tmp_path), tolerance_deg=0.05, raise_on_failure=True)
    out = verify_reference_parity(ChessFlyZipAdapter(tmp_path), tolerance_deg=0.05, raise_on_failure=False)
    if out["passed"] is not False:
        raise RuntimeError("verify_reference_parity must fail when bump_lost differs from ChessFly definition")
    mcns_rec = next(r for r in out["records"] if r["kind"] == "own" and r["key"] == "mcns|clean")
    if mcns_rec["passed"] is not False or mcns_rec.get("bump_lost_passed") is not False:
        raise RuntimeError(f"Expected mcns|clean to fail on bump_lost mismatch, got {mcns_rec}")


def test_connectometwin_sha256_manifest(references_dir: Path) -> None:
    import hashlib

    manifest = references_dir / "connectometwin" / "SHA256SUMS.txt"
    if not manifest.is_file():
        raise FileNotFoundError(f"Missing SHA-256 manifest: {manifest}")
    lines = [ln.strip() for ln in manifest.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if len(lines) < 9:
        raise RuntimeError(f"Expected at least 9 entries in SHA256SUMS.txt, got {len(lines)}")
    base = references_dir / "connectometwin"
    for line in lines:
        expected_hex, rel_path = line.split(None, 1)
        target = base / rel_path
        if not target.is_file():
            raise FileNotFoundError(f"Missing referenced file: {target}")
        actual_hex = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual_hex != expected_hex:
            raise RuntimeError(f"SHA-256 mismatch for {rel_path}: {actual_hex} != {expected_hex}")
