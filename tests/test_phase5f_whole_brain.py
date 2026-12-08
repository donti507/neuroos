"""Phase 5F tests for 139,255-neuron whole-brain index and sparse circuit discovery."""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.experimental
from fastapi.testclient import TestClient

from neuroos.api import create_app
from neuroos.sdk import NeuroOSClient


@pytest.fixture(autouse=True)
def _enable_experimental(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEUROOS_EXPERIMENTAL", "1")


def test_phase5f_whole_brain_index_and_circuit_discovery(references_dir: Path, tmp_path: Path) -> None:
    app = create_app(references_dir=references_dir, cache_dir=tmp_path)
    with NeuroOSClient(app=app) as sdk:
        stats = sdk.whole_brain_stats()
        assert stats["total_proofread_neurons"] == 139255
        assert stats["simulation_supported_neurons"] == 433
        assert stats["anatomically_explorable_only"] == 138822
        assert stats["neuropils_indexed"] == 79

        nps = sdk.whole_brain_neuropils(limit=5)
        assert len(nps) == 5
        assert nps[0]["total_presynapses"] > 0

        res = sdk.search_whole_brain(neuropil="EB", simulation_supported_only=True, limit=10)
        assert res["total"] > 0
        assert all(item["simulation_supported"] == 1 for item in res["items"])

        partners = sdk.get_partners("fafb", 0, direction="both", min_weight=1.0)
        assert partners["node"]["index"] == 0
        assert len(partners["downstream"]) > 0 or len(partners["upstream"]) > 0

        paths = sdk.find_pathways("fafb", 0, 49, max_hops=3, min_weight=1.0)
        assert len(paths["paths"]) > 0

        sub = sdk.extract_subnetwork("fafb", [0, 49], hops=1, min_weight=5.0)
        assert sub["simulation_supported"] is True
        assert sub["n_nodes"] >= 2
        assert sub["n_edges"] >= 1
