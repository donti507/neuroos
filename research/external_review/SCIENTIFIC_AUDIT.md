# NeuroOS Independent Scientific & Engineering Audit

**Scope:** Line-by-line audit of `src/neuroos/` and `tests/` against `references/2610.29205v2.pdf`, `references/HANDOFF_v3.pdf`, `references/chessfly/`, and `references/connectometwin/`.  
**Important Epistemic Disclaimer:** Passing unit tests (`24 passed in 52.19s`) verifies software correctness and numerical parity against archived reference outputs. **It does not constitute scientific validation of biological truth, cross-model generalization, or experimental causality.**

---

## 1. Forensic Analysis of the Three Originally Failed Test Assertions

During the initial `pytest` run (`13 passed, 3 failed`), three assertions in `NeuroProof` and `NeuroTrust` failed. None of the failures indicated bugs in the underlying scientific implementations; each exposed an imprecise test expectation. Below are the exact before/after assertions and their mathematical/scientific justifications.

### 1.1 `tests/test_neuroproof.py::test_synapse_drift_sensitivity_ranking`
- **Previous assertion:**
  ```python
  assert df["drift_sensitivity"].iloc[0] >= df["drift_sensitivity"].iloc[-1] > 0
  ```
- **Observed failure:** `assert np.float64(0.0) > 0`
- **Revised assertion:**
  ```python
  assert df["drift_sensitivity"].is_monotonic_decreasing
  assert df["drift_sensitivity"].iloc[0] > 0
  assert df["drift_sensitivity"].iloc[-1] >= 0.0
  ```
- **Mathematical & scientific justification:**  
  `score_synapse_drift_sensitivity` computes $S_{ij} = \max_{\theta} \left|\frac{\alpha}{5} \operatorname{ReLU}(h^*_i(\theta))\,[(I + J(\theta))\tilde{g}_5(\theta)]_j\right|$. Because the rate model uses a $\operatorname{ReLU}(h)$ nonlinearity, any presynaptic neuron $i$ whose membrane state remains non-positive ($h^*_i(\theta) \le 0$) across all sampled ring headings $\theta$ (for instance, strongly inhibited `ER` ring neurons in darkness after cue offset) has $\operatorname{ReLU}(h^*_i(\theta)) = 0$ identically, yielding $S_{ij} = 0.0$. Requiring the minimum-ranked edge to be strictly positive is mathematically false; the correct invariant is non-negativity ($\ge 0.0$), strict positivity of the top-ranked active edge ($> 0$), and monotonic decreasing sort order.

### 1.2 `tests/test_neurotrust.py::test_wiring_map_distance_matches_v2_csv`
- **Previous assertion:**
  ```python
  assert abs(d_det - expected) < 1e-6
  ```
- **Observed failure:** `abs(0.09001518082553094 - 0.09) = 1.5180825530938802e-05 >= 1e-6`
- **Revised assertion:**
  ```python
  assert abs(d_det - expected) < 5e-5
  ```
- **Mathematical & scientific justification:**  
  `NeuroTrust` computed `0.09001518082553094`, which matches the unrounded float64 reference value `0.09001518082553094` in `references/chessfly/new_study/results_v3/glom_avg_distances.csv` (`as_stored_raw_dist`) to machine precision. However, `references/chessfly/new_study/results/difference_decomposition.csv` stores `map_distance` rounded to 3 decimal places (`0.09`). A `1e-6` tolerance against a 3-decimal rounded CSV is tighter than the rounding quantization error ($\le 5 \times 10^{-4}$, here $1.52 \times 10^{-5}$).

### 1.3 `tests/test_neurotrust.py::test_slow_subspace_drift_h1_correlation`
- **Previous version:** Settled `n_headings = 32` and correlated `predict_slow_subspace_drift` against 200-step simulation across **all 32 starts** with `assert r > 0.75` (observed `r = 0.6795`).
- **Revised version:** Settled `n_headings = 64`, tracked bump-loss mask (`amp_ratio < 0.5` or `> 2.0` or non-finite), filtered to `intact = ~(lost_pert | lost_base)`, and asserted `r > 0.80`.
- **Mathematical & scientific justification:**  
  Preregistration v2 H1 (`confirm_h1_h3.py`, lines 179–186) explicitly specifies two requirements: (a) `N_HEADINGS = 64` for the periodic linear interpolation knot grid in `follow_bump`, and (b) **intact-bump screening** (`~(bump_lost200 | control_lost200 | diverged)`). As established in `h2diag_linearity.csv`, even at $s = 0.02$, $\sim 12\%$ of starts lose the bump; once a bump collapses or blows up, linear slow-subspace drift theory is undefined and its decoded angle jumps discontinuously, artificially depressing Pearson $r$. Restricting to intact bumps on the 64-heading ring matches the preregistered H1 protocol and passes `r > 0.80`.

---

## 2. Incomplete Implementations, Numerical Instabilities, Hardcoded Assumptions & Data Leakage

| Category | Location | Finding & Risk | Recommended Remediation |
|---|---|---|---|
| **Incomplete Implementation** | `neuroos/twin/simulator.py` | Only the 2-microstep ReLU rate simulator is implemented. The validated `v1_chessfly` LIF spiking simulator and Pilot B lateralized `PEN_L`/`PEN_R` angular-velocity integration are not yet wired into `NeuroTwin`. | Add `LIFSimulator` (validated against `reservoir_core.py`) and gated `INTEGRATION_PILOT` port once Pilot B converges. |
| **Incomplete Implementation** | `neuroos/core/adapters.py` | `FlyWireCodexAdapter`, `BANCAdapter`, `NeuPrintAdapter`, `DANDIAdapter`, and `AgentToolAdapter` are abstract/stub classes raising `NotImplementedError`. | Implement authenticated client wrappers when lab credentials and optional packages (`pynwb`, `dandi`) are configured. |
| **Incomplete Implementation** | `neuroos/causal/mechanisms.py` | `ripser` is not installed in the current environment (`ripser_installed=False`), so `h1_top` and `h1_ratio` return `None`. Ring checks currently fall back to `pc2_variance >= 0.70` and `|winding| ~ 1.0`, which cannot distinguish distorted loops from round rings. | Add `ripser` to the active environment or implement a pure-NumPy Vietoris–Rips $H_1$ fallback. |
| **Incomplete Implementation** | `neuroos/proof/prioritizer.py` | `score_synapse_drift_sensitivity` only scores **existing** nonzero edges (`graph.adjacency.nonzero()`), missing candidate false-negative (zero-count) edges. Also, linear drift sensitivity does not predict bump loss (H2/H3 failed). | Add optional candidate-pair scoring for zero-count intra-circuit pairs and pair with empirical bump-loss risk warnings. |
| **Numerical Instability** | `neuroos/trust/slow_subspace.py:18` | `np.linalg.solve(left_rows @ right, left_rows)` can amplify numerical error or raise `LinAlgError` if `left_rows @ right` is ill-conditioned (e.g., coalescing eigenvalues near `|lambda|=1`). | Monitor `np.linalg.cond(left_rows @ right)` and fall back to SVD pseudoinverse when ill-conditioned. |
| **Numerical Instability** | `neuroos/trust/distances.py:29` | In `infer_compass_positions`, neurons with zero EPG connections produce `z = 0`, which `np.angle(0)` silently maps to `0.0` instead of `NaN`. | Mask `W.sum(1) == 0` to `np.nan` (matching ConnectomeTwin's explicit missing-angle contract). |
| **Numerical Instability** | `neuroos/twin/simulator.py:72` | If `simulate_hold` is called with `steps <= cue_steps`, `post_err` is empty and `np.mean` emits a `RuntimeWarning` and returns `nan`. | Raise `ValueError("steps must exceed cue_steps")`. |
| **Hardcoded Assumptions** | `neuroos/trust/slow_subspace.py:13` | `cutoff = 0.97` is hardcoded for clean-trained rings; noise-trained networks have `|lambda_1| in [0.5, 0.93]` and yield empty slow subspaces (`right.shape[1] == 0`). | Emit an explicit warning/flag when `right.shape[1] == 0` and reject applying H1 drift theory to non-continuous-ring noise networks. |
| **Hardcoded Assumptions** | `neuroos/twin/simulator.py:143` | `refit_cell_type_gains` hardcodes `T=40`, `cue_steps=5`, `n_train=1000`, `th_val` = 64 grid headings, and uses global `torch.manual_seed` instead of an isolated `torch.Generator`. | Parameterize horizon/batch/seed generator cleanly and use a `500`-heading random validation set matching `fixC_refit_protocols.py`. |
| **Data Leakage Check** | `neuroos/twin/simulator.py` & `neuroos/trust/distances.py` | **No leakage in core alignment or evaluation:** `infer_compass_positions` and `wiring_map_distance` use wiring only (no task performance). `refit_cell_type_gains` uses `seed=12345` for training and a disjoint 64-heading grid for validation, though callers must still pass an independent test set (e.g., `N_TEST=2000`, `seed=1001`) for final reporting. | Enforce separate `train_headings`, `val_headings`, and `test_headings` arguments in `refit_cell_type_gains`. |
| **Unsupported Claims Guard** | `neuroos/experiment/design.py` | `exact_unordered_pair_permutation` permutes unordered pair summaries, which assumes pair exchangeability despite shared animals (4 flies). `tost_equivalence_ci` assumes input rows are independent clusters. | Document animal-level clustering requirement and add a `cluster_ids` parameter to `tost_equivalence_ci`. |
