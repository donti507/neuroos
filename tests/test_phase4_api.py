"""Phase 4 FastAPI backend integration tests."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from neuroos.api import create_app


def test_phase4_api_health_openapi_and_datasets(references_dir: Path, tmp_path: Path) -> None:
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        assert h.json()["api_version"] == "v1"

        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        assert "/api/v1/twin/simulate" in openapi.json()["paths"]

        ds_list = client.get("/api/v1/datasets")
        assert ds_list.status_code == 200
        versions = {d["version"] for d in ds_list.json()}
        assert {"fafb", "mcns", "hemibrain", "banc"}.issubset(versions)

        ds_detail = client.get("/api/v1/datasets/fafb")
        assert ds_detail.status_code == 200
        assert ds_detail.json()["epistemic_tag"] == "ESTABLISHED_V2"

        missing = client.get("/api/v1/datasets/nonexistent_fly")
        assert missing.status_code == 404
        assert missing.json()["error_code"] == "RESOURCE_NOT_FOUND"


def test_phase4_api_six_modules_epistemic_labels_and_cache(references_dir: Path, tmp_path: Path) -> None:
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        # 1. NeuroTwin (validated parity) + disk caching
        r1 = client.post("/api/v1/twin/simulate", json={"version": "fafb", "steps": 40, "n_headings": 16})
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["is_validated_capability"] is True
        assert d1["bump_lost_definition"] == "epg_norm_vs_settled_ring"
        assert d1["cache_hit"] is False

        r2 = client.post("/api/v1/twin/simulate", json={"version": "fafb", "steps": 40, "n_headings": 16})
        assert r2.status_code == 200
        assert r2.json()["cache_hit"] is True

        # 2. NeuroTrust (explicitly EXPLORATORY, cross-fly C-1 fixed)
        tr = client.post("/api/v1/trust/analyze", json={"source": "fafb", "target": "mcns", "s": 0.02})
        assert tr.status_code == 200
        assert tr.json()["epistemic_tag"] == "EXPLORATORY"
        assert tr.json()["is_validated_capability"] is False

        # 3. NeuroCausal (explicitly IN_SILICO_CAUSAL)
        ca = client.post("/api/v1/causal/intervene", json={"version": "fafb", "target_prefix": "Delta7", "n_headings": 16})
        assert ca.status_code == 200
        assert ca.json()["epistemic_tag"] == "IN_SILICO_CAUSAL"
        assert ca.json()["is_validated_capability"] is False
        assert "not experimentally confirmed" in ca.json()["disclaimer"].lower()

        # 4. NeuroProof (explicitly EXPLORATORY)
        pr = client.post("/api/v1/proof/prioritize", json={"version": "fafb", "release_b": "fafb_buhmann", "n_headings": 8})
        assert pr.status_code == 200
        assert pr.json()["epistemic_tag"] == "EXPLORATORY"
        assert pr.json()["is_validated_capability"] is False

        # 5. NeuroExperiment
        ex = client.post(
            "/api/v1/experiment/design",
            json={
                "candidates": [
                    {"name": "low_tau", "n_flies": 4, "networks_per_fly": 3, "tau_fly": 0.3, "sigma_net": 0.2},
                    {"name": "high_tau", "n_flies": 4, "networks_per_fly": 3, "tau_fly": 1.0, "sigma_net": 0.2},
                ]
            },
        )
        assert ex.status_code == 200
        assert ex.json()["ranked_designs"][0]["name"] == "low_tau"

        # 6. NeuroReproduce (validated parity)
        rep = client.post("/api/v1/reproduce/verify")
        assert rep.status_code == 200
        assert rep.json()["parity"]["passed"] is True
        assert rep.json()["is_validated_capability"] is True

        # Strict schema rejects unknown fields
        bad = client.post("/api/v1/twin/simulate", json={"version": "fafb", "unknown_field": 123})
        assert bad.status_code == 422


def test_phase4_api_async_jobs_and_persistence(references_dir: Path, tmp_path: Path) -> None:
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        sub = client.post(
            "/api/v1/jobs",
            json={
                "module": "experiment",
                "payload": {
                    "candidates": [
                        {"name": "design_a", "n_flies": 4, "networks_per_fly": 2, "tau_fly": 0.4, "sigma_net": 0.2}
                    ]
                },
            },
        )
        assert sub.status_code == 202
        job_id = sub.json()["job_id"]

        status_data = None
        for _ in range(40):
            poll = client.get(f"/api/v1/jobs/{job_id}")
            assert poll.status_code == 200
            status_data = poll.json()
            if status_data["status"] in {"succeeded", "failed"}:
                break
            time.sleep(0.05)

        assert status_data is not None and status_data["status"] == "succeeded"
        assert status_data["result"]["ranked_designs"][0]["name"] == "design_a"
        assert (tmp_path / "jobs.db").exists()

        listed = client.get("/api/v1/jobs")
        assert listed.status_code == 200
        assert any(j["job_id"] == job_id for j in listed.json())
