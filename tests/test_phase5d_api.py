"""Phase 5D FastAPI backend integration tests for extended diagnostics and endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from neuroos.api import create_app


def test_phase5d_twin_trajectory_and_trust_diagnostics(references_dir: Path, tmp_path: Path) -> None:
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        twin_res = client.post(
            "/api/v1/twin/simulate",
            json={"version": "fafb", "steps": 40, "n_headings": 16, "include_trajectory": True},
        )
        assert twin_res.status_code == 200
        twin_json = twin_res.json()
        assert twin_json["is_simulated_activity"] is True
        traj = twin_json["trajectory"]
        assert traj is not None
        assert traj["is_simulated_activity"] is True
        assert len(traj["headings_deg"]) == 16
        assert len(traj["error_trace_deg"]) == 40
        assert len(traj["epg_activity_trial0"]) == 40

        trust_res = client.post(
            "/api/v1/trust/analyze",
            json={"source": "fafb", "target": "mcns", "s": 0.02, "include_diagnostics": True},
        )
        assert trust_res.status_code == 200
        trust_json = trust_res.json()
        assert trust_json["epistemic_tag"] == "EXPLORATORY"
        diag = trust_json["diagnostics"]
        assert diag is not None
        assert len(diag["spectrum"]["lam1_per_state"]) > 0
        assert len(diag["family_labels"]) == 6
        assert len(diag["family_delta_matrix"]) == 6
        assert diag["same_fly"] is False


def test_phase5d_causal_proof_experiment_reproduce_and_mesh_501(references_dir: Path, tmp_path: Path) -> None:
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        # Causal silenced indices
        ca = client.post(
            "/api/v1/causal/intervene",
            json={"version": "fafb", "target_prefix": "Delta7", "n_headings": 16},
        )
        assert ca.status_code == 200
        ca_json = ca.json()
        assert isinstance(ca_json["silenced_indices"], list)
        assert len(ca_json["silenced_indices"]) > 0

        # Proof rank + verify-fd
        pr = client.post(
            "/api/v1/proof/prioritize",
            json={"version": "fafb", "release_b": "fafb_buhmann", "n_headings": 8},
        )
        assert pr.status_code == 200
        top_edge = pr.json()["top_edges"][0]
        fd = client.post(
            "/api/v1/proof/verify-fd",
            json={"version": "fafb", "edge_pairs": [[top_edge["pre_idx"], top_edge["post_idx"]]]},
        )
        assert fd.status_code == 200
        assert fd.json()["epistemic_tag"] == "EXPLORATORY"
        assert len(fd.json()["results"]) == 1

        # Experiment Fix B sign-flip & TOST
        st = client.post(
            "/api/v1/experiment/stats",
            json={"fly_effects": [4.2, 3.8, 5.1, 4.7], "tost_diffs": [4.2, 3.8, 5.1, 4.7], "margin": 15.0},
        )
        assert st.status_code == 200
        assert st.json()["epistemic_tag"] == "V3_AUDIT"
        assert "sign_flip" in st.json()
        assert "tost" in st.json()

        # Reproduce export script
        exp = client.get("/api/v1/reproduce/export-script?version=fafb&steps=40&seed=0")
        assert exp.status_code == 200
        assert "SimulationRequest" in exp.text

        # Job cancel (404 on unknown, 200 on submitted)
        missing_cancel = client.delete("/api/v1/jobs/nonexistent_job_id")
        assert missing_cancel.status_code == 404

        submitted = client.post("/api/v1/jobs", json={"module": "reproduce", "payload": {}})
        assert submitted.status_code == 202
        job_id = submitted.json()["job_id"]
        cancelled = client.delete(f"/api/v1/jobs/{job_id}")
        assert cancelled.status_code == 200

        # Neuropil mesh: FAFB14 serves genuine PLY (200); MCNS rejects substitution (501)
        mesh_fafb = client.get("/api/v1/anatomy/mesh/fafb/EB")
        assert mesh_fafb.status_code == 200
        assert mesh_fafb.json()["vertex_count"] == 252
        mesh_mcns = client.get("/api/v1/anatomy/mesh/mcns/EB")
        assert mesh_mcns.status_code == 501
        assert mesh_mcns.json()["error_code"] == "NOT_IMPLEMENTED"
