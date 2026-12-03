# NeuroOS Mathematical Verification Report

This report documents the independent verification of all six NeuroOS modules against the original **ChessFly** / **ConnectomeTwin** algorithms, **arXiv:2610.29205v2**, and **v3** records (`HANDOFF_v3.pdf`, `PREREGISTRATION_V2.md`, `STATISTICAL_ANALYSIS_PLAN.md`), together with analytical boundary tests in [test_audit_independent.py](file:///e:/NeuroOS/tests/test_audit_independent.py).

---

## 1. Module-by-Module Parity Verification

| Module | Reference Implementation / Record | Verified Invariants & Tolerances | Status |
|---|---|---|---|
| **1. NeuroTwin** | `connectometwin/web/data/reference.json`, `engine.mjs`, `stage4d_final.py`, `gap4_noorman_drift.py` | **46/46** `reference.json` cases (14 own, 28 weight-scale, 4 transplant) match within **$\le 0.05^\circ$**; bitwise deterministic across repeated calls; `fit_msd_diffusion` recovers known $(D=0.04, \sigma=0.1)$ within tolerance; `refit_cell_type_gains` cold-start smoke converges on 19 FlyWire types. | **Verified** (Rate model); LIF & Pilot B **Unimplemented** |
| **2. NeuroTrust** | `wiring_maps.py`, `difference_decomposition.csv`, `fixA_depth_matched_distances.py`, `confirm_h1_h3.py` | `wiring_map_distance(fafb, fafb_buhmann, mcns)` = `0.090015` (matches `difference_decomposition.csv` `0.09` within rounding and `glom_avg_distances.csv` `0.09001518` to `1e-12`); `mcns_v09` vs `mcns` = `0.0`; Fix A depth-matched excess $> 0$ (`fafb` vs `fafb_buhmann`); H1 slow-subspace 200-step drift correlates at **$r > 0.80$** on intact `fafb` starts ($s=0.02$). | **Verified** |
| **3. NeuroCausal** | `mechanism.py`, `h4_all.py`, `PREREGISTRATION_V2.md` | Ideal unit circle yields `pc2_variance = 1.0`, `|winding| = 1.0`, `radius_cv = 0.0`; $\Delta 7$ silencing on `mcns` increases 40-step error (`pre < post`) and tags output `IN_SILICO_CAUSAL`. | **Verified** (PCA/winding/Jacobian); Ripser $H_1$ **Skipped** (`ripser` not installed) |
| **4. NeuroProof** | `drift_check1c.py`, `export_demo_data.py` | Edge drift-sensitivity $S_{ij}$ matches analytical gradient of 5-step slow-subspace projection ($\ge 0$, monotonic decreasing); `banc_v626` vs `banc` diff identifies added, removed, and 3–4 synapse edges; cross-fly diff raises `ValueError`. | **Verified** |
| **5. NeuroExperiment** | `fixB_dependence_aware_stats.py`, `fixB_stats.csv` | `exact_fly_sign_flip` on $n=4$ flies yields exact minimum one-sided $p = 1/2^4 = 0.0625$ (matches `fixB_stats.csv` row `3 H2`); `exact_unordered_pair_permutation` on $n=8$ monotone pairs yields exact $p = 1/8! = 1/40320$; `tost_equivalence_ci` correctly rejects $\pm 15^\circ$ equivalence on wide diffs and accepts on $\pm 2^\circ$ diffs; `expected_information_gain` ranks informative > uninformative experiments. | **Verified** |
| **6. NeuroReproduce** | `AGENTS.md`, `HANDOFF_v3.pdf` | Captures `git_sha`, SHA-256 connectome checksums, seeds, and `EpistemicStatus` into valid JSON `ProvenanceManifest`; `references/` remains 100% unmodified (`git status`). | **Verified** |

---

## 2. Independent Analytical & Boundary Tests Added (`test_audit_independent.py`)

To avoid circular validation against only ChessFly outputs, eight independent mathematical tests were added:
1. `test_wrap_angle_boundary_cases`: Branch cuts at $0, \pm\pi, \pm 2\pi, 3\pi/2$.
2. `test_zero_synapse_graph_stability`: Empty adjacency matrix ($C = 0$) does not divide by zero in spectral scaling or `simulate_hold`.
3. `test_analytical_2d_rotation_jacobian_spectrum`: Exact $2 \times 2$ rotation matrix $R(\theta)$ constructed via $W = 2R - I$ recovers $|\lambda_1| = |\lambda_2| = 1.0$ to $10^{-12}$ and biorthogonal $U_{\text{dual}} V = I_2$ to $10^{-12}$.
4. `test_ideal_circle_ring_geometry_metrics`: Analytical unit circle recovers `pc2_variance = 1.0`, `|winding| = 1.0`, `radius_cv = 0.0` to $10^{-12}$.
5. `test_self_map_identity_and_mcns_v09_parity`: `mcns_v09` vs `mcns` distance $= 0.0$ and identity transplant preserves `error_40` to $10^{-12}$.
6. `test_deterministic_simulation_and_manifest_serialization`: Bitwise-identical `decoded_theta` traces across runs and valid JSON round-trip.
7. `test_cross_fly_release_diff_rejected`: Enforces `fly_id` match in `audit_release_diff`.
8. `test_fixb_exact_pair_permutation_vs_v3_csv`: Exact $1/8!$ permutation $p$-value and TOST acceptance inside $\pm 15^\circ$.
