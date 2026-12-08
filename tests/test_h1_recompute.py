"""H1 parity: NeuroOS predict_slow_subspace_drift must reproduce ChessFly confirm_h1_h3.csv.

Reference: references/chessfly (public donti507/chessfly, new_study/). Status: VERIFIED parity test.
Independent check by Claude on 7 Dec 2026 gave max |diff| 6.0e-05 rad (-> fafb) and 6.1e-06 rad
(-> mcns_neuprint) over 64 headings each.
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from neuroos.trust.slow_subspace import predict_slow_subspace_drift

STUDY = Path(__file__).resolve().parents[1] / "references" / "chessfly" / "new_study"
SOURCE = "mcns|neuron|0|0.0"
SCALE = 0.02
TOL_RAD = 8.7e-4  # 0.05 deg, same tolerance as the 46-case parity gate


@pytest.fixture(scope="module")
def chessfly(tmp_path_factory):
    if not (STUDY / "code" / "confirm_h1_h3.py").exists():
        pytest.fail(f"ChessFly reference missing at {STUDY}")
    nets = tmp_path_factory.mktemp("nets")
    with zipfile.ZipFile(STUDY / "networks" / "hd_networks_all.zip") as zf:
        zf.extractall(nets)
    sys.path.insert(0, str(STUDY / "code"))
    import confirm_h1_h3 as cf  # noqa: E402  (reference code, used unchanged)
    import drift_check1 as d1  # noqa: E402

    d1.NETWORK_DIR = nets / "networks"
    wirings = d1.load_wirings()
    params = STUDY / "results_v3" / "stage4d_params.npz"
    if not params.exists():
        params = STUDY / "results" / "stage4d_params.npz"
    cf.SMOKE_NETWORK = SOURCE
    ring = next(cf.clean_rings(wirings, params, smoke=True))
    maps = cf.load_maps(STUDY / "networks")
    counts = {k: len(v[1]) for k, v in wirings.items()}
    table = pd.read_csv(STUDY / "results_v3" / "confirm_h1_h3.csv")
    return cf, wirings, ring, maps, counts, table


@pytest.mark.slow
@pytest.mark.parametrize("target", ["fafb", "mcns_neuprint"])
def test_h1_predictions_match_chessfly(chessfly, target):
    cf, wirings, ring, maps, counts, table = chessfly
    idx = cf.target_in_source_order(maps, counts, ring.source, target)
    mapped = wirings[target][0][np.ix_(idx, idx)]
    perturbed = (ring.weights + SCALE * (mapped * np.exp(ring.gain)[:, None] - ring.weights)).astype(
        ring.weights.dtype
    )
    # NeuroOS expects a full-length readout (n neurons), zeros outside EPG.
    readout = np.zeros((len(ring.epg),) + ring.readout.shape[1:], ring.readout.dtype)
    readout[ring.epg] = ring.readout
    out = predict_slow_subspace_drift(
        ring.states, ring.theta, ring.weights, perturbed, ring.epg, readout, ring.offset
    )
    predicted = np.asarray(out["predicted_change_200"])
    ref = (
        table[(table.network == SOURCE) & (table.target == target) & np.isclose(table.scale, SCALE)]
        .sort_values("start")["predicted_change200"]
        .to_numpy()
    )
    if len(ref) != 64 or len(predicted) != 64:
        raise ValueError(f"expected 64 headings, got ref={len(ref)} neuroos={len(predicted)}")
    valid = np.isfinite(predicted) & np.isfinite(ref)
    if valid.sum() != 64:
        raise ValueError(f"only {valid.sum()} of 64 headings finite")
    max_diff = float(np.abs(predicted - ref).max())
    if max_diff > TOL_RAD:
        raise AssertionError(f"H1 parity failed for {target}: max |diff| {max_diff:.3e} rad > {TOL_RAD}")
    if str(out.get("epistemic_tag")).upper().startswith("CONFIRMATORY"):
        raise AssertionError("function must not self-label CONFIRMATORY")
