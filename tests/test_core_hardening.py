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
    if res.bump_lost_definition != "not_computed":
        raise RuntimeError(f"Expected bump_lost_definition='not_computed' when bump_lost_mask is None, got {res.bump_lost_definition!r}")


def test_parity_gate_fails_on_bump_lost_mismatch(references_dir: Path, tmp_path: Path) -> None:
    import json
    import shutil
    from neuroos.core.adapters import ChessFlyZipAdapter
    from neuroos.reproduce.manifest import verify_reference_parity

    # Copy minimal ConnectomeTwin public JSONs + SHA256SUMS.txt to tmp_path and inject a mismatched bump_lost
    ct_data = references_dir / "connectometwin_public"
    tmp_ct = tmp_path / "connectometwin_public"
    tmp_ct.mkdir(parents=True)
    for fn in ["reference.json", "maps.json", "fafb.json", "mcns.json", "banc.json", "hemibrain.json", "fafb_buhmann.json", "fafb_unfiltered.json", "mcns_neuprint.json"]:
        shutil.copy2(ct_data / fn, tmp_ct / fn)

    ref_path = tmp_ct / "reference.json"
    ref_obj = json.loads(ref_path.read_text(encoding="utf-8"))
    # Inject impossible bump_lost=1.0 on mcns|clean (settled ring does not lose bump)
    ref_obj["own"]["mcns|clean"]["bump_lost"] = 1.0
    ref_bytes = json.dumps(ref_obj).encode("utf-8")
    ref_path.write_bytes(ref_bytes)

    import hashlib
    ref_sha = hashlib.sha256(ref_bytes).hexdigest()
    sums = (ct_data / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    new_sums = [f"{ref_sha}  connectometwin/web/data/reference.json" if ln.endswith("reference.json") else ln for ln in sums]
    (tmp_ct / "SHA256SUMS.txt").write_text("\n".join(new_sums) + "\n", encoding="utf-8")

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

    base = references_dir / "connectometwin_public"
    manifest = base / "SHA256SUMS.txt"
    if not manifest.is_file():
        raise FileNotFoundError(f"Missing SHA-256 manifest: {manifest}")
    lines = [ln.strip() for ln in manifest.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if len(lines) < 9:
        raise RuntimeError(f"Expected at least 9 entries in SHA256SUMS.txt, got {len(lines)}")
    for line in lines:
        expected_hex, rel_path = line.split(None, 1)
        target = base / Path(rel_path).name
        if not target.is_file():
            raise FileNotFoundError(f"Missing referenced file: {target}")
        actual_hex = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual_hex != expected_hex:
            raise RuntimeError(f"SHA-256 mismatch for {rel_path}: {actual_hex} != {expected_hex}")


def test_connectometwin_sha256_mismatch_raises(references_dir: Path, tmp_path: Path) -> None:
    import shutil
    from neuroos.core.adapters import ChessFlyZipAdapter

    ct_pub = references_dir / "connectometwin_public"
    tmp_pub = tmp_path / "connectometwin_public"
    shutil.copytree(ct_pub, tmp_pub)
    (tmp_pub / "reference.json").write_text("{}", encoding="utf-8")
    adapter = ChessFlyZipAdapter(tmp_path)
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        adapter.load_connectometwin_reference()


@pytest.mark.slow
def test_fresh_clone_parity_with_only_chessfly(references_dir: Path, tmp_path: Path) -> None:
    import shutil
    import subprocess
    from neuroos.core.adapters import ChessFlyZipAdapter
    from neuroos.reproduce.manifest import verify_reference_parity

    clone_dir = tmp_path / "neuroos_clone"
    proc = subprocess.run(
        ["git", "clone", "--no-hardlinks", "--branch", "core-hardening", ".", str(clone_dir)],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git clone failed: {proc.stderr}")
    shutil.copytree(references_dir / "chessfly", clone_dir / "references" / "chessfly")
    out = verify_reference_parity(ChessFlyZipAdapter(clone_dir / "references"), tolerance_deg=0.05)
    if out["passed"] is not True or out["cases_checked"] != 46 or out.get("bump_loss_cases_checked") != 4:
        raise RuntimeError(f"Fresh clone parity failed: {out}")


def test_parity_gate_reports_skipped_when_stage4d_missing(references_dir: Path, tmp_path: Path) -> None:
    import shutil
    from neuroos.core.adapters import ChessFlyZipAdapter
    from neuroos.reproduce.manifest import verify_reference_parity

    shutil.copytree(references_dir / "connectometwin_public", tmp_path / "connectometwin_public")
    shutil.copy2(references_dir / "bump_loss_cases.json", tmp_path / "bump_loss_cases.json")

    out = verify_reference_parity(ChessFlyZipAdapter(tmp_path), tolerance_deg=0.05)
    if out["passed"] is not True or out["cases_checked"] != 46:
        raise RuntimeError(f"Expected 46-case ConnectomeTwin parity to pass, got {out}")
    if out.get("bump_loss_passed") is not None:
        raise RuntimeError(f"Expected bump_loss_passed=None when Stage 4d missing, got {out.get('bump_loss_passed')!r}")
    if out.get("bump_loss_cases_checked") != 0:
        raise RuntimeError(f"Expected bump_loss_cases_checked=0, got {out.get('bump_loss_cases_checked')}")
    if not str(out.get("bump_loss_status", "")).startswith("SKIPPED:"):
        raise RuntimeError(f"Expected bump_loss_status='SKIPPED: ...', got {out.get('bump_loss_status')!r}")


@pytest.mark.slow
def test_run_twin_settles_unperturbed_ring_for_bump_loss(references_dir: Path) -> None:
    from neuroos.api.contracts import NeuroOSBackend, SimulationRequest

    backend = NeuroOSBackend(references_dir)
    expected_cases = [
        ("fafb", 0.0, 0.98, 0.0),
        ("hemibrain", 0.5, 1.0, 0.0),
        ("banc", 0.5, 1.02, 0.078),
        ("fafb", 0.0, 1.02, 1.0),
    ]
    for version, noise, scale, exp_bl in expected_cases:
        out = backend.run_twin(
            SimulationRequest(
                version=version,
                seed=0,
                noise_level=noise,
                steps=200,
                scale=scale,
                n_headings=64,
            )
        )
        got = round(float(out["bump_lost_fraction"]), 3)
        if got != exp_bl:
            raise RuntimeError(f"run_twin bump_lost mismatch for {version} noise={noise} scale={scale}: {got} != {exp_bl}")


def test_bump_loss_cases_reference_file_and_parity(references_dir: Path) -> None:
    import json
    from neuroos.core.adapters import ChessFlyZipAdapter
    from neuroos.reproduce.manifest import verify_reference_parity

    bl_path = references_dir / "bump_loss_cases.json"
    if not bl_path.is_file():
        raise FileNotFoundError(f"Missing read-only reference file: {bl_path}")
    cases = json.loads(bl_path.read_text(encoding="utf-8"))
    if len(cases) != 4:
        raise RuntimeError(f"Expected 4 bump-loss cases, got {len(cases)}")
    out = verify_reference_parity(ChessFlyZipAdapter(references_dir), tolerance_deg=0.05)
    if out.get("bump_loss_cases_checked") != 4 or out.get("passed") is not True:
        raise RuntimeError(f"Parity gate did not verify all 4 bump_loss_cases: {out}")


def test_import_api_contracts_without_torch() -> None:
    import os
    import subprocess
    import sys

    code = (
        "import importlib.abc, sys\n"
        "class _BlockTorch(importlib.abc.MetaPathFinder):\n"
        "    def find_spec(self, fullname, path, target=None):\n"
        "        if fullname == 'torch' or fullname.startswith('torch.'):\n"
        "            raise ModuleNotFoundError('No module named torch')\n"
        "sys.meta_path.insert(0, _BlockTorch())\n"
        "import neuroos.api.contracts\n"
        "assert 'neuroos.ai' not in sys.modules, 'neuroos.ai should be imported lazily'\n"
    )
    env = {**os.environ, "PYTHONPATH": "src"}
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"Importing neuroos.api.contracts without torch failed:\n{proc.stderr}")
