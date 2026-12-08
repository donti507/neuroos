"""Phase 5B tests for neuroos.anatomy and FastAPI /api/v1/anatomy/* endpoints."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from neuroos.anatomy import get_ctsk_path, parse_ctsk_bundle
from neuroos.api import create_app


@pytest.mark.local_data
def test_ctsk0001_full_and_overview_integrity(references_dir: Path) -> None:
    full = parse_ctsk_bundle(get_ctsk_path(references_dir, "full"), expected_neurons=433)
    assert full["n_neurons"] == 433
    assert full["total_vertices"] == 511_698
    assert full["total_segments"] == 511_265
    assert full["sha256"] == "102b511ff449ff1ad2d13e8d35b0b71b68ad21e523095af2f392eed94004e36a"

    overview = parse_ctsk_bundle(get_ctsk_path(references_dir, "overview"), expected_neurons=433)
    assert overview["n_neurons"] == 433
    assert overview["total_vertices"] == 131_040
    assert overview["total_segments"] == 130_607
    assert overview["sha256"] == "a16d2d42efe78caaedb3fc095fa9b5cedb9eb53c962cdca159847327438b125d"


@pytest.mark.local_data
def test_anatomy_api_endpoints_and_missing_data_guard(references_dir: Path, tmp_path: Path) -> None:
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        cov_fafb = client.get("/api/v1/anatomy/coverage/fafb")
        assert cov_fafb.status_code == 200
        assert cov_fafb.json()["has_skeletons"] is True
        assert cov_fafb.json()["coordinate_space"] == "FAFB14"

        reg = client.get("/api/v1/anatomy/regions/fafb")
        assert reg.status_code == 200
        assert reg.json()["hierarchy"]["id"] == "FBbt:00003624"

        neu = client.get("/api/v1/anatomy/neurons/fafb")
        assert neu.status_code == 200
        assert neu.json()["n_neurons"] == 433
        assert all(n["has_skeleton"] for n in neu.json()["neurons"])

        man = client.get("/api/v1/anatomy/manifest/fafb")
        assert man.status_code == 200
        assert len(man.json()["neurons"]) == 433

        geo_over = client.get("/api/v1/anatomy/geometry/fafb?lod=overview")
        assert geo_over.status_code == 200
        assert geo_over.headers["x-ctsk-segments"] == "130607"
        assert geo_over.content[:8] == b"CTSK0001"

        geo_full = client.get("/api/v1/anatomy/geometry/fafb?lod=full")
        assert geo_full.status_code == 200
        assert geo_full.headers["x-ctsk-segments"] == "511265"

        prov = client.get("/api/v1/anatomy/provenance/fafb")
        assert prov.status_code == 200
        assert "CC BY 4.0" in prov.json()["license"]

        # Never substitute FlyWire skeletons for mCNS, hemibrain, or BANC
        for other in ("mcns", "hemibrain", "banc"):
            cov_o = client.get(f"/api/v1/anatomy/coverage/{other}")
            assert cov_o.status_code == 200
            assert cov_o.json()["has_skeletons"] is False
            geo_o = client.get(f"/api/v1/anatomy/geometry/{other}")
            assert geo_o.status_code == 501
            assert geo_o.json()["error_code"] == "NOT_IMPLEMENTED"

        syn = client.get("/api/v1/anatomy/synapses/fafb")
        assert syn.status_code == 501
