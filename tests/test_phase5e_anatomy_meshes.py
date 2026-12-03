"""Phase 5E Track C tests for verified FAFB14 neuropil PLY meshes and API endpoints."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from neuroos.anatomy.meshes import list_available_meshes, load_neuropil_mesh
from neuroos.api import create_app


def test_fafb14_neuropil_mesh_catalog_and_eb_coordinates() -> None:
    cat = list_available_meshes("fafb")
    assert cat["supported"] is True
    assert cat["coordinate_space"] == "FAFB14"
    assert cat["units"] == "micrometers"
    assert cat["count"] == 78
    codes = {r["code"] for r in cat["regions"]}
    assert {"EB", "PB", "FB", "NO", "AL_L", "LH_L", "MB_CA_L", "ME_L"}.issubset(codes)

    eb = load_neuropil_mesh("fafb", "EB")
    assert eb["vertex_count"] == 252
    assert eb["triangle_count"] == 506
    assert 485.0 < eb["bbox_min_um"][0] < 490.0
    assert 555.0 < eb["bbox_max_um"][0] < 560.0

    with pytest.raises(NotImplementedError):
        load_neuropil_mesh("mcns", "EB")


def test_anatomy_mesh_api_endpoints(references_dir: Path, tmp_path: Path) -> None:
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with TestClient(app) as client:
        r_list = client.get("/api/v1/anatomy/meshes/fafb")
        assert r_list.status_code == 200
        assert r_list.json()["count"] == 78

        r_eb = client.get("/api/v1/anatomy/mesh/fafb/EB")
        assert r_eb.status_code == 200
        assert r_eb.json()["region_code"] == "EB"
        assert r_eb.json()["triangle_count"] == 506

        r_mcns = client.get("/api/v1/anatomy/mesh/mcns/EB")
        assert r_mcns.status_code == 501
