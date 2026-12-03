"""End-to-end 6-module milestone integration test."""

import numpy as np
import pytest

from neuroos.pipelines.fly_compass_milestone import run_fly_compass_milestone


def test_fly_compass_milestone_requires_explicit_stats_inputs(references_dir):
    with pytest.raises(TypeError):
        run_fly_compass_milestone(references_dir=references_dir, n_headings=16)  # type: ignore[call-arg]


def test_fly_compass_milestone_end_to_end(references_dir):
    out = run_fly_compass_milestone(
        fly_effects=np.array([0.5, 0.4, 0.6, 0.55]),
        tost_diffs=np.array([-30.0, 5.0, 12.0, 28.0]),
        references_dir=references_dir,
        n_headings=16,
    )
    assert out["twin"]["own_200"].error_40 < 2.0
    assert out["twin"]["transplant_200"].error_40 > 80.0
    assert out["trust"]["fixa"]["excess_mean"] > 0.0
    assert out["causal"]["post_error_40"] > out["causal"]["pre_error_40"]
    assert len(out["proof"]["top_sensitive_edges"]) == 10
    assert out["experiment"]["eig_ranking"][0]["name"] == "uniform_1pct"
    assert out["reproduce"]["parity"]["passed"] is True
    assert out["reproduce"]["manifest"]["metrics"]["parity_cases"] == 46
