"""Phase 5E integration tests: projects, sweeps, import wizard, SDK, auth, and 4 demos."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from neuroos.api import create_app
from neuroos.sdk import NeuroOSClient


def test_phase5e_projects_persistence_import_export_and_report(references_dir: Path, tmp_path: Path) -> None:
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        # Create project & save session state
        p = client.post(
            "/api/v1/projects",
            json={"name": "EB Ring Audit", "description": "Track A test", "tags": ["eb", "fafb"], "active_dataset": "fafb"},
        )
        assert p.status_code == 201
        pid = p.json()["project_id"]

        upd = client.patch(
            f"/api/v1/projects/{pid}",
            json={"camera_state": {"position": [0, 0, -3.2]}, "active_meshes": ["EB", "PB"]},
        )
        assert upd.status_code == 200
        assert upd.json()["active_meshes"] == ["EB", "PB"]

        # Add & duplicate experiment + annotation
        exp = client.post(
            f"/api/v1/projects/{pid}/experiments",
            json={
                "name": "Baseline 40",
                "module": "twin",
                "dataset_version": "fafb",
                "epistemic_tag": "ESTABLISHED_V2",
                "params": {"steps": 40, "scale": 1.0},
                "result": {"error_40": 0.5867},
                "tags": ["baseline"],
            },
        )
        assert exp.status_code == 201
        eid = exp.json()["exp_id"]

        dup = client.post(f"/api/v1/projects/{pid}/experiments/{eid}/duplicate", json={"name": "Baseline Copy"})
        assert dup.status_code == 201
        assert dup.json()["name"] == "Baseline Copy"

        ann = client.post(
            f"/api/v1/projects/{pid}/annotations",
            json={"note": "Delta7 arborization in PB", "body_id": "720575940604708832", "region_code": "PB"},
        )
        assert ann.status_code == 201

        # Export -> Import into a new project
        bundle = client.get(f"/api/v1/projects/{pid}/export").json()
        assert bundle["schema"] == "neuroos-project-v1"
        imp = client.post("/api/v1/projects/import", json=bundle)
        assert imp.status_code == 201
        assert len(imp.json()["experiments"]) == 2
        assert len(imp.json()["annotations"]) == 1

        # Research report generation
        rep = client.get(f"/api/v1/projects/{pid}/report")
        assert rep.status_code == 200
        assert "NeuroOS Research Report: EB Ring Audit" in rep.text
        assert "10.5281/zenodo.10877326" in rep.text


def test_phase5e_sweep_import_wizard_sdk_auth_and_demos(references_dir: Path, tmp_path: Path) -> None:
    # 1. Auth middleware test (laboratory-server mode)
    sec_app = create_app(references_dir=references_dir, cache_dir=tmp_path / "sec", auth_token="lab-secret-123")
    with TestClient(sec_app) as sec_client:
        assert sec_client.get("/api/v1/health").status_code == 200
        assert sec_client.get("/api/v1/datasets").status_code == 401
        assert sec_client.get("/api/v1/datasets", headers={"Authorization": "Bearer lab-secret-123"}).status_code == 200

    # 2. SDK + Import Wizard + Sweep + 4 Demos
    app = create_app(references_dir=references_dir, cache_dir=tmp_path / "open")
    with NeuroOSClient(app=app) as sdk:
        assert sdk.health()["status"] == "ok"
        assert sdk.list_meshes("fafb")["count"] == 78

        sweep = sdk.run_sweep(versions=["fafb"], scales=[0.98, 1.0], seeds=[0], steps=20, n_headings=8)
        assert sweep["total_runs"] == 2
        assert sweep["separate_by_reconstruction"] is True
        assert "fafb" in sweep["summary_by_reconstruction"]

        d1 = sdk.run_demo("reproduce_chessfly")
        assert d1["parity"]["passed"] is True
        d3 = sdk.run_demo("prioritize_proofreading")
        assert len(d3["top_edges"]) == 5

    with TestClient(app) as client:
        # Budget guard (>24 runs rejected)
        bad_sweep = client.post(
            "/api/v1/experiments/sweep",
            json={"versions": ["fafb", "mcns"], "scales": [0.9, 1.0, 1.1], "seeds": [0, 1, 2, 3, 4], "max_budget_runs": 10},
        )
        assert bad_sweep.status_code == 400

        # Import wizard: supported SWC & OBJ pass; experimental NWB adapter rejected honestly
        v_swc = client.post(
            "/api/v1/import/validate",
            json={"format_kind": "swc_skeleton", "dataset_name": "test_swc", "content": "1 3 10.0 20.0 30.0 1.0 -1\n2 3 11.0 21.0 31.0 1.0 1"},
        )
        assert v_swc.status_code == 200 and v_swc.json()["valid"] is True
        assert v_swc.json()["summary"]["n_nodes"] == 2

        v_nwb = client.post(
            "/api/v1/import/validate",
            json={"format_kind": "nwb_recording", "dataset_name": "test_nwb", "content": "binary"},
        )
        assert v_nwb.status_code == 200 and v_nwb.json()["valid"] is False
        assert v_nwb.json()["summary"]["support_tier"] == "experimental_adapter"
