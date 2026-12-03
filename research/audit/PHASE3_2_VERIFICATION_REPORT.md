# NeuroOS Phase 3.2: Remediation Verification Report

**Date:** 2026-12-03  
**Archive Created:** [`NeuroOS_Phase3_1_Review.zip`](file:///e:/NeuroOS/NeuroOS_Phase3_1_Review.zip) (56 files, 108.0 KB; excludes `.venv`, caches, `.git`, and large raw data)  
**Verification Script:** `verify_phase3_2.py` (scratch) & [`tests/test_phase3_1_remediation.py`](file:///e:/NeuroOS/tests/test_phase3_1_remediation.py)

---

## 1. Targeted Verification of CRITICAL & HIGH Issues

### CRITICAL `C-1` (Cross-Fly Mapping Direction)
- **Verification:** Checked `load_target_in_source_order(source, target)` across all **12** directed pairs of `("fafb", "mcns", "hemibrain", "banc")` — every index array has `len == n_src` and `max < n_tgt`.
- **Probe `pA`/`pB` Reproduction:** `NeuroOSBackend.run_trust(src, tgt)` now succeeds on all 12 pairs (previously failed on cross-fly pairs such as `fafb->mcns` and `hemibrain->banc` due to `load_transplant_map` returning length `n_tgt`).
- **Mutation Check:** Verified `len(load_transplant_map("fafb", "mcns")) != n_fafb` while `len(load_target_in_source_order("fafb", "mcns")) == n_fafb`.

### CRITICAL `C-2` (Settled-Ring Bump Loss vs Readout Flag)
- **Verification:** Compared `bump_lost_vs_settled_ring` against ChessFly's `pL.py` reference loop (`||relu(h_EPG)||` leaving `[0.5, 2.0] * ||relu(h*_EPG)||` over 200 bias-only steps from settled `ring`) across all **8** `(version, seed, noise)` combinations (`fafb|s0|n0.0`, `fafb|s1|n0.0`, `mcns|s0|n0.0`, `hemibrain|s1|n0.0`, `banc|s2|n0.0`, `banc|s0|n0.0`, `fafb|s0|n0.5`, `mcns|s0|n0.5`). Exact match (`0.0 == 0.0` on all 8 intact base cases).
- **Label Separation:** `SimResult` records `bump_lost_definition="readout_amp_vs_cue_end"` and `readout_amp_ratio_flag`, while `NeuroOSBackend.run_twin` reports `bump_lost_definition="epg_norm_vs_settled_ring"` alongside `readout_amp_ratio_flag_fraction`.

### HIGH `H-1` (Non-`assert` Parity Gate under `python -O`)
- **Clean Gate (`python -O`):** Passed **46/46** `reference.json` cases (`max_abs_diff_deg = 0.000482° <= 0.05°`, `3.10 s`).
- **Corrupted Reference Gate (`python -O`):** Deliberately added `+5.0°` to `mcns|clean` in a temporary copy of `reference.json`; `verify_reference_parity` raised `ParityError`:
  `1/46 reference parity cases exceeded 0.05 deg: [{'kind': 'own', 'key': 'mcns|clean', 'got_deg': 0.66293, 'expected_deg': 5.66293, 'diff_deg': 5.0, 'passed': False}]`.

### HIGH `H-2`, `H-3`, `H-4`, `H-5`, `H-6`, `H-7`
- **`H-2`:** `exact_animal_label_permutation` rejects invalid `alternative` (`"two-sided"`) and incomplete pair dictionaries.
- **`H-3` & `H-7` (`banc|seed 2`):** `predict_slow_subspace_drift` now yields `valid=True`, `valid_fraction=0.875` (`56/64` headings), `NaN` confined to the 8 invalid headings, and `epistemic_tag="EXPLORATORY"`.
- **`H-4`:** `run_fly_compass_milestone()` without caller-supplied `fly_effects` and `tost_diffs` raises `TypeError`; `target_depth` is derived from `banc.adjacency.sum()`.
- **`H-5`:** `jacobian_spectrum` reports `lam1_max`, `frac_unstable`, `unstable_amplitude = lam1_max > 1.0`, and `NaN` for `return_over_drift` when unstable.
- **`H-6`:** `tost_equivalence_ci` uses exact Student-t 90% CI of the mean (`method="tost_t_ci"`, `n >= 3`), achieving `<= 0.07` Type-I error at the `15.0°` boundary over 1,000 Monte Carlo null trials at `n=4`.

---

## 2. Mutation & Statistical Confirmation Summary

| Check | Result |
|---|---|
| `M1` horizon scaling (`z_theta(200) == 2 * z_theta(100)`) | **Passed** (`atol=1e-12`) |
| `M5` convention (`effective_speed == direct_displacement / 200`) | **Passed** (`atol=1e-12`) |
| Cross-fly mapping mutation (`load_transplant_map` vs `load_target_in_source_order`) | **Passed** |
| `exact_fly_sign_flip` ($K=4$ minimum $p$) | `0.0625` ($1/16$) |
| `exact_animal_label_permutation` ($K=4$ minimum $p$) | `0.04167` ($1/24$) |

---

## 3. Unresolved Scientific Limitations (Documented Honestly)

1. **$K=4$ Animal Sample-Size Ceiling:** With only 4 archived flies (`FAFB`, `mCNS`, `Hemibrain`, `BANC`), exact animal-level permutation has a minimum attainable $p = 1/24 = 0.0417$ (and $1/16 = 0.0625$ for sign-flip), which cannot survive Holm multiple-testing correction across a family of hypotheses. Fresh independent connectomes ($K > 4$) are required.
2. **`NeuroTrust` M1/M5 Confirmatory Validation Pending:** M1 (`z_theta`, `Gamma_T`) and M5 (`S_T(lambda^2)`) remain `EXPLORATORY` until evaluated on fresh preregistered seeds per `PREREGISTRATION_V3_PHASE3.md`.
3. **`NeuroProof` Fast-Mode Truncation:** Analytical edge sensitivity uses the slow subspace (`|lambda| > 0.97`) and exhibits ~12.4% relative discrepancy against full nonlinear 5-step finite differences on `fafb` due to fast-mode transients.
4. **`NeuroCausal` Random-Ablation Baseline:** Silencing 42 random neurons (~30% of the 138-neuron `fafb` compass circuit) yields higher 40-step hold error (`75.55°`) than silencing the 42 `Delta7` neurons (`69.49°`), underscoring the need to report matched random-ablation controls rather than raw `Delta7` error alone.
5. **External Live Adapters & Spiking Simulator:** Live `FlyWireCodexAdapter`, `BANCAdapter`, `NeuPrintAdapter`, `DANDIAdapter`, and spiking `LIFSimulator` remain unimplemented (`NotImplementedError`).
