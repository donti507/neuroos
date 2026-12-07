"""Tests for NeuroCausal: in-silico Delta7 silencing positive control and ring geometry."""

import pytest

from neuroos.causal.mechanisms import run_silencing_intervention
from neuroos.core.contracts import EpistemicStatus


def test_delta7_silencing_positive_control(chessfly_adapter):
    pytest.importorskip("ripser", exc_type=ImportError)
    mcns = chessfly_adapter.load_graph("mcns")
    params = chessfly_adapter.load_stage4d_params("mcns", seed=0, noise_level=0.0)
    report = run_silencing_intervention(mcns, params, target_prefix="Delta7", steps=40)
    assert report["epistemic_tag"] == EpistemicStatus.IN_SILICO_CAUSAL.value
    assert report["n_silenced"] > 0
    assert report["post_error_40"] > report["pre_error_40"]
    assert report["pre_geometry"]["pc2_variance"] >= 0.70
    assert report["pre_geometry"]["h1_top"] is not None
    assert report["pre_geometry"]["h1_top"] > 0.3
    assert report["pre_geometry"]["h1_ratio"] >= 3.0
