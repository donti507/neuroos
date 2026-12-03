"""Tests for NeuroProof: synapse drift-sensitivity ranking and release diff audit."""

from neuroos.proof.prioritizer import audit_release_diff, score_synapse_drift_sensitivity


def test_synapse_drift_sensitivity_ranking(chessfly_adapter):
    fafb = chessfly_adapter.load_graph("fafb")
    params = chessfly_adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    df = score_synapse_drift_sensitivity(fafb, params, n_headings=16)
    assert len(df) == fafb.n_edges
    assert df["drift_sensitivity"].is_monotonic_decreasing
    assert df["drift_sensitivity"].iloc[0] > 0
    assert df["drift_sensitivity"].iloc[-1] >= 0.0


def test_banc_release_diff_audit(chessfly_adapter):
    v626 = chessfly_adapter.load_graph("banc_v626")
    v888 = chessfly_adapter.load_graph("banc")
    diff = audit_release_diff(v626, v888)
    assert diff["fly_id"] == "banc"
    assert diff["added_edges"] > 0 and diff["removed_edges"] > 0
    assert diff["low_synapse_3_4_b"] > 0
