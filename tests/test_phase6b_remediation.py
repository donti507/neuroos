"""Phase 6B regression tests closing P6A-F01, P6A-F05, and P6A-F06."""

from __future__ import annotations

import math

import numpy as np
import pytest

pytestmark = pytest.mark.experimental

from neuroos.ai.evidence import evaluate_scientific_reliability, holm_bonferroni
from neuroos.biophys import SimulationConfig, StimulusSpec, run_biological_simulation
from neuroos.compute.distributed_ddp import run_torch_distributed_simulation
from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.trust.slow_subspace import jacobian_spectrum
from neuroos.twin.simulator import settle_ring


def test_p6a_f01_composed_2step_jacobian_matches_fd_and_full_precision_exp_euler() -> None:
    adapter = ChessFlyZipAdapter("references")
    g = adapter.load_graph("fafb")
    p = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    W_eff = g.signed_normalized_matrix() * np.exp(p.g)[:, None]
    ring, _, _ = settle_ring(W_eff, g.family_masks(), p, n_headings=8)

    spec_eq = jacobian_spectrum(ring, W_eff, mode="equilibrium_j1_sq", stride=1)
    spec_2s = jacobian_spectrum(ring, W_eff, mode="chain_rule_2step", bias_u=p.bv, stride=1)
    assert spec_eq["mode"] == "equilibrium_j1_sq"
    assert spec_2s["mode"] == "chain_rule_2step"

    # Independent central FD of 2-microstep map at state 0
    h0 = ring[0]
    eps = 1e-6
    n = h0.size
    J_fd = np.zeros((n, n), dtype=np.float64)
    for j in range(n):
        dh = np.zeros(n, dtype=np.float64)
        dh[j] = eps
        def _s2(s: np.ndarray) -> np.ndarray:
            h1 = 0.5 * s + 0.5 * (np.maximum(s, 0.0) @ W_eff + p.bv)
            return 0.5 * h1 + 0.5 * (np.maximum(h1, 0.0) @ W_eff + p.bv)
        J_fd[:, j] = (_s2(h0 + dh) - _s2(h0 - dh)) / (2.0 * eps)
    lam1_fd = float(np.sort(np.abs(np.linalg.eigvals(J_fd.T)))[::-1][0])
    assert abs(float(spec_2s["lam1_per_state"][0]) - lam1_fd) < 1e-6

    # Invalid mode raises
    with pytest.raises(ValueError, match="Unsupported jacobian_spectrum mode"):
        jacobian_spectrum(ring, W_eff, mode="bad_mode")

    # Full-precision exp_euler reaches machine precision when round_traces=False
    v_exact = -65.0 + 10.0 * 1.0 * (1.0 - math.exp(-40.0 / 20.0))
    res = run_biological_simulation(
        SimulationConfig(
            n_neurons=1, model_type="lif", solver="exp_euler", dt_ms=1.0, duration_ms=40.0,
            weight_scale=0.0, v_thresh_mv=1e6, v_rest_mv=-65.0, tau_m_ms=20.0, r_m_mohm=10.0,
            device="cpu", round_traces=False,
            stimulus=StimulusSpec(kind="constant", amplitude=1.0, start_ms=0.0, end_ms=40.0),
        )
    )
    assert abs(float(res["v_traces_mv"][-1][0]) - v_exact) < 1e-11


def test_p6a_f06_strong_holm_bonferroni_and_anti_promotion_assertions() -> None:
    hb = holm_bonferroni([0.03, 0.01, 0.04, 0.20], alpha=0.05)
    # Exact monotonic adjusted p-values: sorted [0.01*4=0.04, 0.03*3=0.09, 0.04*2=0.09, 0.20*1=0.20]
    assert hb[1]["holm_adjusted_p"] == pytest.approx(0.04, abs=1e-6)
    assert hb[1]["reject_null"] is True
    assert hb[0]["holm_adjusted_p"] == pytest.approx(0.09, abs=1e-6)
    assert hb[2]["holm_adjusted_p"] == pytest.approx(0.09, abs=1e-6)
    assert hb[3]["holm_adjusted_p"] == pytest.approx(0.20, abs=1e-6)
    assert hb[3]["reject_null"] is False

    rel = evaluate_scientific_reliability(claim="test", epistemic_tag="IN_SILICO_CAUSAL", n_animals=4)
    assert rel["confirmatory_eligible"] is False
    assert len(rel["promotion_blockers"]) >= 1


def test_p6a_f05_ddp_gloo_equivalence() -> None:
    ddp = run_torch_distributed_simulation(n_neurons=64, world_size=2, duration_ms=20.0, seed=0)
    assert ddp["exact_equivalence"] is True
    assert ddp["max_per_neuron_spike_diff"] == 0
