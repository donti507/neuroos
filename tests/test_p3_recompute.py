"""Recomputation parity test for Confirmatory P3 10-step bump-loss early warning."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from neuroos.core.contracts import EpistemicStatus
from neuroos.trust.early_warning import (
    early_warning_label,
    load_frozen_x2b_model,
    score_p3_bump_loss,
)

P3_TEST_NETWORKS = ("mcns|neuron|0|0.5", "hemibrain|neuron|0|0.5")


def _extract_groups(neurons_df: pd.DataFrame) -> np.ndarray:
    return neurons_df["type"].astype(str).str.extract(r"^(ER|PEN|EPG)")[0].to_numpy()


@pytest.mark.parametrize("network_name", P3_TEST_NETWORKS)
def test_p3_recompute_matches_p3_starts(chessfly_adapter, references_dir, network_name):
    results_dir = references_dir / "chessfly" / "new_study" / "results_v3"
    networks_df = pd.read_csv(results_dir / "p3_networks.csv")
    net_row = networks_df.loc[networks_df["network"] == network_name].iloc[0]
    assert net_row["screen"] == "included"

    source = str(net_row["source"])
    seed = int(net_row["seed"])
    noise_level = float(network_name.split("|")[-1])

    frozen = load_frozen_x2b_model(results_dir / "x2b_frozen_model.json")
    scales = np.asarray(frozen["protocol"]["scales"], dtype=np.float64)

    starts_df = pd.read_csv(results_dir / "p3_starts.csv", float_precision="round_trip")
    net_starts = starts_df.loc[starts_df["network"] == network_name].copy()
    assert len(net_starts) > 0

    src_graph = chessfly_adapter.load_graph(source)
    params = chessfly_adapter.load_stage4d_params(source, seed=seed, noise_level=noise_level)

    groups = _extract_groups(src_graph.neurons)
    er_mask = groups == "ER"
    pen_mask = groups == "PEN"
    epg_mask = groups == "EPG"

    normalized = src_graph.signed_normalized_matrix().astype(np.float32)
    gain = np.exp(params.g.astype(np.float32))[:, None]
    weights = normalized * gain
    bias = (params.bc.astype(np.float32) * er_mask + params.bv.astype(np.float32) * pen_mask).astype(np.float32)
    cue_weights = params.Wc.astype(np.float32)
    readout = params.R[epg_mask].astype(np.float32)
    offset = params.r.astype(np.float32)

    targets = sorted(net_starts["target"].unique())
    assert len(targets) > 0

    for target in targets:
        tgt_graph = chessfly_adapter.load_graph(target)
        mapped = chessfly_adapter.load_target_in_source_order(source, target)
        tgt_weights = tgt_graph.signed_normalized_matrix().astype(np.float32)[np.ix_(mapped, mapped)] * gain
        delta = tgt_weights.astype(np.float64) - weights
        perturbed = (weights + scales[:, None, None] * delta).astype(weights.dtype)

        res = score_p3_bump_loss(
            weights=weights,
            perturbed=perturbed,
            bias=bias,
            cue_weights=cue_weights,
            er_mask=er_mask,
            epg_mask=epg_mask,
            readout=readout,
            offset=offset,
            scales=scales,
            frozen_model=frozen,
            hold_trained_compass_rate=True,
        )
        assert res["label"] == "VERIFIED"
        assert res["epistemic_status"] == EpistemicStatus.CONFIRMATORY_PASSED

        ref = (
            net_starts.loc[net_starts["target"] == target]
            .sort_values(["scale", "start"])
            .reset_index(drop=True)
        )
        assert len(ref) == len(res["prob_any_loss"])
        for col in (
            "rho_current",
            "epg_activity_mask_change",
            "prob_collapse",
            "prob_intact",
            "prob_runaway",
            "prob_any_loss",
        ):
            np.testing.assert_allclose(
                res[col],
                ref[col].to_numpy(dtype=np.float64),
                rtol=0.0,
                atol=1e-6,
                equal_nan=True,
                err_msg=f"Mismatch in {col} for {network_name} -> {target}",
            )


def test_early_warning_output_label_contract():
    assert early_warning_label(True) == "VERIFIED"
    assert early_warning_label(False) == "EXPERIMENTAL"
