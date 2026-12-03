# NeuroOS Phase 3.1: Independent Audit Remediation Report

**Date:** 2026-12-03  
**Audit Source:** `research/external_review/NEUROOS_PHASE3_CODE_REVIEW.md` & `research/external_review/phase3_probes/`  
**Scope:** Remediation of all **2 CRITICAL**, **7 HIGH**, **15 MEDIUM**, and **12 LOW** findings without modifying `references/` or weakening existing acceptance criteria.

---

## 1. Executive Summary

- **All 2 CRITICAL (`C-1`, `C-2`) and 7 HIGH (`H-1`–`H-7`) issues are resolved and verified** with dedicated regression tests in [`tests/test_phase3_1_remediation.py`](file:///e:/NeuroOS/tests/test_phase3_1_remediation.py).
- **All 15 MEDIUM (`M-1`–`M-15`) and 12 LOW (`L-1`–`L-12`) issues are resolved** (with `L-12` documented here as an addendum note to preserve the immutable archived `PREREGISTRATION_V3_PHASE3.md`).
- **Full Test Suite:** `python -m pytest -v` passed **50/50 tests** (0 failures, 0 skipped; 2 existing `ripser` transpose warnings in `test_fly_compass_milestone_end_to_end`).
- **Parity Gate under `python -O`:** `verify_reference_parity` passed **46/46** `reference.json` cases with `max_abs_diff_deg = 0.000482° <= 0.05°`.
- **Reference Boundary Preserved:** No files inside `references/` or `research/preregistration/` were modified.

---

## 2. Issue-Resolution Matrix

### CRITICAL

| ID | Underlying Problem | Mathematical / Engineering Solution | Code Location | Regression Test |
|---|---|---|---|---|
| **C-1** | `load_transplant_map(source, target)` returns target→source gather indices (`len == n_tgt`), so `W_tgt[np.ix_(m, m)]` failed on all cross-fly calls (`fafb->mcns`, `hemibrain->banc`, etc.). | Added `ChessFlyZipAdapter.load_target_in_source_order(source, target)` returning source→target indices (`len == n_src`, `max < n_tgt`) and switched `NeuroOSBackend.run_trust` & `run_fly_compass_milestone` to it. | [`adapters.py`](file:///e:/NeuroOS/src/neuroos/core/adapters.py#L270-L272), [`contracts.py`](file:///e:/NeuroOS/src/neuroos/api/contracts.py#L101), [`fly_compass_milestone.py`](file:///e:/NeuroOS/src/neuroos/pipelines/fly_compass_milestone.py#L75-L76) | `test_c1_all_12_cross_fly_target_in_source_order` (all 12 directed fly pairs) |
| **C-2** | `simulate_hold` labelled `amp_ratio` vs `t=cue_steps-1` as `bump_lost_mask`, diverging from ChessFly's `||relu(h_EPG)||` leaving `[0.5, 2.0] * ||relu(h*_EPG)||` relative to the settled ring `h*`. | Added `bump_lost_vs_settled_ring(ring, W_eff, masks, params, horizon)` in `simulator.py`; added `readout_amp_ratio_flag` & `bump_lost_definition` to `SimResult`; updated `NeuroOSBackend.run_twin` to return ChessFly `bump_lost_fraction` (`epg_norm_vs_settled_ring`) alongside `readout_amp_ratio_flag_fraction`. | [`simulator.py`](file:///e:/NeuroOS/src/neuroos/twin/simulator.py#L131-L157), [`contracts.py`](file:///e:/NeuroOS/src/neuroos/core/contracts.py#L106-L108), [`contracts.py`](file:///e:/NeuroOS/src/neuroos/api/contracts.py#L84-L93) | `test_c2_bump_lost_vs_settled_ring_definition` |

### HIGH

| ID | Underlying Problem | Mathematical / Engineering Solution | Code Location | Regression Test |
|---|---|---|---|---|
| **H-1** | `verify_reference_parity` used `assert` (stripped under `python -O`) and omitted structured diff/bump-loss records. | Defined `ParityError(RuntimeError)`, replaced `assert` with explicit failure collection & `raise ParityError`, and recorded per-case `records` + `bump_lost` checks when present. | [`manifest.py`](file:///e:/NeuroOS/src/neuroos/reproduce/manifest.py#L110-L215) | `test_h1_parity_gate_non_assert_and_raises_on_tight_tolerance` + `python -O` run |
| **H-2** | `exact_animal_label_permutation` silently treated any non-`"greater"` string as `"less"` and lacked pair-key/finiteness checks. | Validated `alternative in {"greater", "less"}`, `n_animals >= 2`, complete pair keys in both dicts, and finiteness. | [`design.py`](file:///e:/NeuroOS/src/neuroos/experiment/design.py#L199-L208) | `test_h2_exact_animal_label_permutation_validates_inputs` |
| **H-3** | `predict_slow_subspace_drift` voided all 64 headings to `NaN` if any single active mask was empty/ill-conditioned. | Added `valid_heading` boolean mask, `valid_fraction`, `min_valid_fraction=0.75`, and preserved valid headings while keeping `NaN` only on invalid headings. | [`slow_subspace.py`](file:///e:/NeuroOS/src/neuroos/trust/slow_subspace.py#L218-L240) | `test_h3_h7_predict_slow_subspace_partial_validity_and_tag` (`banc\|seed 2`) |
| **H-4** | `run_fly_compass_milestone` hardcoded synthetic `fly_effects`, `tost_diffs`, invented EIG means, and magic `target_depth=141579`. | Required caller-supplied `fly_effects` and `tost_diffs` (raising `TypeError` if omitted), derived `target_depth = float(banc.adjacency.sum())`, and removed invented EIG means. | [`fly_compass_milestone.py`](file:///e:/NeuroOS/src/neuroos/pipelines/fly_compass_milestone.py#L30-L105) | `test_fly_compass_milestone_requires_explicit_stats_inputs` |
| **H-5** | `jacobian_spectrum` averaged `lam1`, `lam2` across states (hiding `|lambda_1| > 1` subsets) and clamped `return_over_drift`. | Returned per-state `lam1_per_state`, `lam2_per_state`, `lam1_max`, `frac_unstable`, `unstable_amplitude = lam1_max > 1.0`, and `NaN` `return_over_drift` when `lam1 >= 1.0`. | [`slow_subspace.py`](file:///e:/NeuroOS/src/neuroos/trust/slow_subspace.py#L97-L125) | `test_h5_jacobian_spectrum_reports_per_state_instability` |
| **H-6** | `tost_equivalence_ci` used percentile bootstrap of the median (anti-conservative at `n=4`, accepting `n=1`). | Replaced with exact `(1 - 2*alpha)` Student-t 90% CI of the mean (`n >= 3`, finiteness and margin/alpha checks). | [`design.py`](file:///e:/NeuroOS/src/neuroos/experiment/design.py#L112-L145) | `test_h6_tost_equivalence_ci_valid_coverage_and_validation` (1000-trial null Type-I error <= 0.07) |
| **H-7** | `predict_slow_subspace_drift` hardcoded `CONFIRMATORY_PASSED` even when `valid=False`. | Defaulted `epistemic_tag` to `EpistemicStatus.EXPLORATORY` and raised `ValueError` if a `CONFIRMATORY_*` tag is passed on an invalid prediction. | [`slow_subspace.py`](file:///e:/NeuroOS/src/neuroos/trust/slow_subspace.py#L145-L240) | `test_h3_h7_predict_slow_subspace_partial_validity_and_tag` |

### MEDIUM & LOW

| ID | Summary of Fix | Code Location |
|---|---|---|
| **M-1** | Added `sensitivity_per_synapse` column and `verify_sensitivity_nonlinear_fd` comparing analytical `d v / d W_ij` against actual nonlinear `settle_ring` + `local_steps` forward drift (measured ~12.4% fast-mode truncation discrepancy on `fafb`). | [`prioritizer.py`](file:///e:/NeuroOS/src/neuroos/proof/prioritizer.py#L75-L180) |
| **M-2** | `ring_geometry_metrics` sorts by `theta` when supplied and evaluates Ripser `h1_pass`; `run_silencing_intervention` supports `n_random_controls` matched random ablations (on `fafb`, 42-neuron random ablation yields `75.55°` vs `69.49°` for `Delta7`). | [`mechanisms.py`](file:///e:/NeuroOS/src/neuroos/causal/mechanisms.py#L14-L125) |
| **M-3** | Added `order: str = "angle"` (`"angle"` or `"reference"`) to `settle_ring`. | [`simulator.py`](file:///e:/NeuroOS/src/neuroos/twin/simulator.py#L170-L207) |
| **M-4** | `simulate_stochastic_and_gain_controlled` draws independent per-trial and per-synapse Bernoulli release masks `(n_trials, n_weak)` instead of sharing one `W_step` across trials. | [`biological.py`](file:///e:/NeuroOS/src/neuroos/twin/biological.py#L115-L155) |
| **M-5** | Extracted shared `advance_microsteps` kernel in `simulator.py` and reused it across `simulate_hold`, `bump_lost_vs_settled_ring`, `settle_ring`, and `simulate_stochastic_and_gain_controlled`. | [`simulator.py`](file:///e:/NeuroOS/src/neuroos/twin/simulator.py#L46-L58), [`biological.py`](file:///e:/NeuroOS/src/neuroos/twin/biological.py#L139) |
| **M-6** | `nested_mc_gaussian_eig` draws fresh inner samples `(n_outer, n_inner)` per outer draw. | [`design.py`](file:///e:/NeuroOS/src/neuroos/experiment/design.py#L280-L290) |
| **M-7** | Documented pair-exchangeability scope and animal-level alternative (`exact_animal_label_permutation`) in `exact_unordered_pair_permutation`. | [`design.py`](file:///e:/NeuroOS/src/neuroos/experiment/design.py#L84) |
| **M-8** | `audit_release_diff` aligns `graph_a` and `graph_b` on shared `bodyId`s and reports `n_common_neurons`, `n_only_a`, `n_only_b`. | [`prioritizer.py`](file:///e:/NeuroOS/src/neuroos/proof/prioritizer.py#L180-L220) |
| **M-9** | `pb_angles` requires `n_rois >= 2`; `extract_epg_bump_metrics` sets zero-sum frames to `NaN` and unwraps phase segment-wise across contiguous finite frames. | [`dandi.py`](file:///e:/NeuroOS/src/neuroos/twin/dandi.py#L15-L90) |
| **M-10** | `ProvenanceManifest` & `create_manifest` record `git_dirty`, `python_version`, `platform`, `package_versions`; `save_manifest` serializes NumPy/Path/`EpistemicStatus` types cleanly. | [`contracts.py`](file:///e:/NeuroOS/src/neuroos/core/contracts.py#L125-L132), [`manifest.py`](file:///e:/NeuroOS/src/neuroos/reproduce/manifest.py#L30-L105) |
| **M-11** | Added `SimulationRequest.__post_init__` validation (`steps > 5`, `n_headings >= 4`, `scale > 0`) and graph/param caching in `NeuroOSBackend`. | [`contracts.py`](file:///e:/NeuroOS/src/neuroos/api/contracts.py#L33-L80) |
| **M-12** | `refit_cell_type_gains` validates inputs & mod-2pi split disjointness before `import torch` and raises `RuntimeError` if all restarts diverge. | [`simulator.py`](file:///e:/NeuroOS/src/neuroos/twin/simulator.py#L253-L370) |
| **M-13** | Added non-tautological regression tests (cross-fly parity, null Type-I error, nonlinear FD vs analytical, stochastic variance, mod-2pi leakage). | [`test_phase3_1_remediation.py`](file:///e:/NeuroOS/tests/test_phase3_1_remediation.py) |
| **M-14** | `load_stage4d_params` uses `allow_pickle=False` and raises `ValueError` on ambiguous multi-match conditions. | [`adapters.py`](file:///e:/NeuroOS/src/neuroos/core/adapters.py#L280-L290) |
| **M-15** | `m5_mode_resolved_drift` returns `per_mode_contributions` and `large_angle_warning` (`|direct_disp| > pi/2`). | [`exploratory_extensions.py`](file:///e:/NeuroOS/src/neuroos/trust/exploratory_extensions.py#L130-L185) |
| **L-1..L-11** | Fixed batch remainder (`min(batch_size, n_perm - start)`), `wrap_angle` `(-pi, pi]` docstring, `hierarchical_fly_eig` zero guards, `non_normal_diagnostics` `max_steps >= 1` guard, `Gamma_T` full-step scan with exact Frobenius pruning + `eigvalsh`, `exact_fly_sign_flip` `K <= 20` guard, finiteness check before `cond`, EIG MC SE + CRN, `EPGt` mask docstring, `perturbation_specificity_control` length validation, and unscaled MDS eigenvector comment. | [`design.py`](file:///e:/NeuroOS/src/neuroos/experiment/design.py), [`simulator.py`](file:///e:/NeuroOS/src/neuroos/twin/simulator.py), [`slow_subspace.py`](file:///e:/NeuroOS/src/neuroos/trust/slow_subspace.py), [`exploratory_extensions.py`](file:///e:/NeuroOS/src/neuroos/trust/exploratory_extensions.py), [`contracts.py`](file:///e:/NeuroOS/src/neuroos/core/contracts.py), [`distances.py`](file:///e:/NeuroOS/src/neuroos/trust/distances.py) |
| **L-12** | **Addendum Note (Preregistration Preserved):** `PREREGISTRATION_V3_PHASE3.md` was left unmodified per `AGENTS.md` / Phase 3.1 instructions. Note that for $K=4$ flies, LOFO/sign-flip permutation yields minimum attainable $p = 1/16 = 0.0625$ (one-sided) or $1/24 = 0.0417$ ($S_4$ pair-arrangement), whereas parametric/bootstrap CIs at $K=4$ have anti-conservative coverage; fresh confirmation networks ($K > 4$) are required for confirmatory hypothesis testing. | [`PHASE3_1_REMEDIATION_REPORT.md`](file:///e:/NeuroOS/research/audit/PHASE3_1_REMEDIATION_REPORT.md) |

---

## 3. Updated Phase 3.1 Benchmarks

Measured on Windows 11 / Python 3.12.10 (`numpy 2.5.4`, `scipy 1.18.1`, `ripser 0.6.15`, `torch 2.11.0+cu128`):

| Benchmark | Measured Result |
|---|---|
| `simulate_hold` (FAFB, 64 headings, 200 steps, dense) | `615.5 ms` |
| `simulate_hold` (FAFB, 64 headings, 200 steps, sparse) | `223.2 ms` |
| `exact_unordered_pair_permutation` ($n=12$, 20,000 perms) | `5.0 ms` |
| `NeuroOSBackend.run_trust('fafb', 'mcns')` (cold / cached) | `6.22 s` / `6.24 s` |
| `verify_reference_parity` (46 cases, `python` & `python -O`) | `3.10 s`, `max_abs_diff_deg = 0.000482°` (`46/46` pass) |
| Full `pytest` suite (`python -m pytest -v`) | `50 passed, 0 failed` (`819.83 s`) |
