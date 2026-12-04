"""Phase 6A Independent Mathematical & Phase 3 Re-Audit Verification (no shared production expected values)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from neuroos.ai.evidence import holm_bonferroni
from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.experiment.design import (
    exact_animal_label_permutation,
    tost_equivalence_ci,
)
from neuroos.reproduce.manifest import ParityError, verify_reference_parity
from neuroos.trust.slow_subspace import jacobian_spectrum, predict_slow_subspace_drift
from neuroos.twin.simulator import bump_lost_vs_settled_ring, settle_ring, simulate_hold, wrap_angle

OUT_DIR = Path("research/phase6a/evidence")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def indep_wrap_angle(x: np.ndarray) -> np.ndarray:
    return np.arctan2(np.sin(x), np.cos(x))


def indep_fd_jacobian(h: np.ndarray, W_eff: np.ndarray, u: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    """Independent central finite-difference Jacobian of the 2-microstep ChessFly map."""
    def step2(state: np.ndarray) -> np.ndarray:
        h1 = 0.5 * state + 0.5 * (np.maximum(state, 0.0) @ W_eff + u)
        h2 = 0.5 * h1 + 0.5 * (np.maximum(h1, 0.0) @ W_eff + u)
        return h2

    n = h.size
    J = np.zeros((n, n), dtype=np.float64)
    for j in range(n):
        dh = np.zeros(n, dtype=np.float64)
        dh[j] = eps
        J[:, j] = (step2(h + dh) - step2(h - dh)) / (2.0 * eps)
    return J.T  # row-vector convention matches left-multiplication J = (dF/dh)^T


def run_all() -> dict[str, object]:
    adapter = ChessFlyZipAdapter("references")

    # 1. 46-case reference parity
    parity = verify_reference_parity(adapter, tolerance_deg=0.05)

    # 2. C-1: All 12 directed cross-fly pairs
    flies = ["fafb", "mcns", "hemibrain", "banc"]
    c1_results = []
    for s in flies:
        g_s = adapter.load_graph(s)
        for t in flies:
            if s == t:
                continue
            g_t = adapter.load_graph(t)
            m = adapter.load_target_in_source_order(s, t)
            c1_results.append({
                "pair": f"{s}->{t}",
                "len_ok": len(m) == g_s.n_neurons,
                "bounds_ok": int(m.min()) >= 0 and int(m.max()) < g_t.n_neurons,
            })

    # 3. Independent circular wrap_angle check
    rng = np.random.default_rng(42)
    angles = rng.uniform(-10 * np.pi, 10 * np.pi, size=1000)
    ang_diff = np.max(np.abs(indep_wrap_angle(wrap_angle(angles) - indep_wrap_angle(angles))))

    # 4. Independent FD Jacobian vs jacobian_spectrum on FAFB settled ring
    g_fafb = adapter.load_graph("fafb")
    p_fafb = adapter.load_stage4d_params("fafb", seed=0, noise_level=0.0)
    W_eff = g_fafb.signed_normalized_matrix() * np.exp(p_fafb.g)[:, None]
    ring, theta, _ = settle_ring(W_eff, g_fafb.family_masks(), p_fafb, n_headings=16)
    spec = jacobian_spectrum(ring, W_eff)

    # Compare 2-microstep Jacobian eigenvalues on state 0 (cue-free hold input u = bv)
    J_fd = indep_fd_jacobian(ring[0], W_eff, p_fafb.bv)
    eigs_fd = np.sort(np.abs(np.linalg.eigvals(J_fd)))[::-1]
    lam1_fd = float(eigs_fd[0])
    lam1_prod = float(spec["lam1_per_state"][0])

    # 5. Adversarial H-1, H-2, H-5, H-6, H-7 checks
    h1_tight_raised = False
    try:
        verify_reference_parity(adapter, tolerance_deg=1e-9)
    except ParityError:
        h1_tight_raised = True

    h2_invalid_alt_raised = False
    try:
        exact_animal_label_permutation({"a": 1.0, "b": 2.0}, {"a": 0.5, "b": 1.5}, alternative="two-sided")
    except ValueError:
        h2_invalid_alt_raised = True

    # 2000-trial TOST Type-I error at boundary mu = margin, n = 4
    tost_rejects = 0
    for i in range(2000):
        samp = rng.normal(loc=15.0, scale=5.0, size=4)
        res_t = tost_equivalence_ci(samp, margin=15.0, alpha=0.05)
        if res_t["equivalent"]:
            tost_rejects += 1
    tost_type1_rate = tost_rejects / 2000.0

    # Independent Holm-Bonferroni check
    raw_p = [0.01, 0.04, 0.03, 0.20]
    hb_prod = holm_bonferroni(raw_p, alpha=0.05)
    # Expected: sorted [0.01*4=0.04, 0.03*3=0.09, 0.04*2=0.09, 0.20*1=0.20] -> [0.04, 0.09, 0.09, 0.20]
    hb_expected = [0.04, 0.09, 0.09, 0.20]
    hb_actual = [round(float(x["holm_adjusted_p"]), 6) for x in hb_prod]

    # H-7 negative check: invalid prediction cannot be tagged CONFIRMATORY_PASSED
    h7_blocked = False
    try:
        empty_ring = np.zeros_like(ring)
        predict_slow_subspace_drift(
            empty_ring, theta, W_eff, W_eff, g_fafb.family_masks()["EPG"], p_fafb.R, p_fafb.r,
            epistemic_tag="CONFIRMATORY_PASSED",
        )
    except Exception:
        h7_blocked = True

    report = {
        "parity_46_passed": parity["passed"],
        "parity_max_abs_diff_deg": parity["max_abs_diff_deg"],
        "c1_all_12_ok": all(r["len_ok"] and r["bounds_ok"] for r in c1_results),
        "wrap_angle_max_err_rad": float(ang_diff),
        "jacobian_lam1_prod_state0": lam1_prod,
        "jacobian_lam1_fd_2step_state0": lam1_fd,
        "jacobian_lam1_diff": abs(lam1_prod - lam1_fd),
        "h1_tight_raises_ParityError": h1_tight_raised,
        "h2_invalid_alt_raises_ValueError": h2_invalid_alt_raised,
        "tost_n4_boundary_type1_error_2000_trials": tost_type1_rate,
        "holm_bonferroni_expected": hb_expected,
        "holm_bonferroni_actual": hb_actual,
        "holm_bonferroni_exact": hb_expected == hb_actual,
        "h7_confirmatory_on_invalid_blocked": h7_blocked,
    }
    (OUT_DIR / "math_and_phase3_reaudit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    run_all()
