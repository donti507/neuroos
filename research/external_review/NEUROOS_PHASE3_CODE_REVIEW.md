# NeuroOS Phase 3 — Independent Source-Code Review

**Scope:** all six scientific modules (NeuroTwin, NeuroTrust, NeuroCausal, NeuroProof, NeuroExperiment, NeuroReproduce) and the backend API facade in `NeuroOS_Phase3_Review.zip`.
**Method:** line-by-line reading of all 24 source files and 11 test files, comparison against the ChessFly reference code (`drift_check1.py`, `drift_check1b.py`, `drift_check1c.py`, `confirm_h1_h3.py`), and execution of the test suite plus 14 independent probe scripts.
**Source modified:** no. All executions ran on a copy (`run/`) or in a scratch directory. The probe scripts are in `review_phase3_probes.zip`.
**Environment actually used:** Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pandas 3.0.5, pytest 9.1.1, ripser 0.6.15, pyarrow 26.0.1, pynwb. The lockfile pins Python 3.12.10 on Windows with numpy 2.5.4 and pandas 3.1.1, so this is not the pinned environment. **torch could not be installed** (no matching distribution reachable from the sandbox).

Line numbers are per-file. "E" means executed by me. "I" means source inspection only.

---

## 0. Verdict (read this first)

| Question | Verdict |
|---|---|
| Is Phase 3 ready for release / for its "Implemented & Parity-Verified" labels? | **No.** 2 CRITICAL and 7 HIGH issues. The 46-case parity gate could not be run, because `reference.json` is not in the zip. The gate is also written with `assert`, so it vanishes under `python -O` (H-1). |
| Is NeuroOS ready for backend API development? | **Conditionally, for infrastructure only.** Schemas, validation, caching, job model and error contract can start now. The scientific endpoints (`run_trust`, `bump_lost_fraction`, H1 validity flags, the statistical tests) must not be exposed until C-1, C-2 and H-1 to H-7 are fixed. |
| Are my proposed M1 and M5 implemented correctly? | **Yes, numerically** (section 2). M1 reproduces my reference ρ_θ and ρ0_θ to 8.9e-8 on 2,304 start values, once row order is aligned. M5 matches an independent all-mode linear recursion with correlation 0.99998. The test suite would not catch a bug in either: 2 of 4 surviving mutants were in M1/M5 (section 8). |
| What most threatens the science? | (1) `simulate_hold.bump_lost_mask` is not the ChessFly bump-loss label; it disagrees by up to 55 percentage points in executed cases (C-2). (2) The API's cross-fly trust path cannot run at all (C-1). (3) `predict_slow_subspace_drift` is tagged `CONFIRMATORY_PASSED` unconditionally, even when `valid=False` (H-7). |

**Issue count:** CRITICAL 2 · HIGH 7 · MEDIUM 15 · LOW 12.

---

## 1. Checklist result (`INDEPENDENT_REVIEW_CHECKLIST.md`)

| # | Item | Result | Basis |
|---|---|---|---|
| 1.1 | Rate-network equations, κ=0.9/ρ, row gain e^{γ_i}, wrapped error t ≥ cue_steps | **PASS** | `simulator.py:94-98`, `:68-75`, `:107`; `core/contracts.py:69-76`. E: reproduces ChessFly ring states. |
| 1.2 | 46-case parity ±0.05° | **NEEDS_REVISION (not verified)** | `reference.json` absent; `manifest.py:66` raises FileNotFoundError. Gate uses `assert` (H-1). **Not executed.** |
| 1.3 | Slow-subspace projector, 5-step accumulation, `follow_bump` | **PASS (algebra) / NEEDS_REVISION (validity, tag)** | Line-for-line identical to `drift_check1c.py:82-119`. Aggregation issues: H-3, H-7. |
| 1.4a | M1: z_θ = 2T[ln ρ′ − ln ρ0] | **PASS** | E: 8.9e-8 vs my reference. |
| 1.4b | M1: Γ_T = (1/2T) ln max_{k≤T}‖J′^{2k}‖ | **NEEDS_REVISION** | Max taken over 10 sampled k, not all k ≤ T (L-5). |
| 1.4c | M5: S_T(λ²), effective_speed = direct/T | **PASS (numerics) / NEEDS_REVISION (scope)** | E: K1. Truncated at \|λ\|>0.97 (M-15). |
| 1.5 | FD sensitivity < 1e-4 | **NEEDS_REVISION** | Passes at exactly 0.0, because the function it differentiates is exactly linear (M-1). |
| 2.1 | Conditioning guard, no pinv | **PASS** | E: Jordan block cond 9.1e15 flagged invalid; no pinv anywhere. |
| 2.2 | Empty slow subspace → NaN, `valid=False` | **PASS locally / FAIL in aggregation** | E: correct per mask, but one empty mask voids the whole network (H-3). |
| 2.3 | NaN angles, zero-synapse graph | **PASS** | Tests pass; E: isolated neuron gets NaN. |
| 2.4 | Invalid horizons raise `ValueError` | **PASS (`simulate_hold`) / UNVERIFIED (refit)** | Refit check is at `simulator.py:240`, but `import torch` at `:236` runs first, so it cannot be reached without torch. |
| 3.1 | Every output carries `EpistemicStatus` | **NEEDS_REVISION** | Tags present but wrong in places: H-7, and `ESTABLISHED_V2` stamped on arbitrary API runs (M-11). |
| 3.2 | NeuroCausal tagged in-silico with disclaimer | **PASS** | `mechanisms.py:86-87`. Positive control only (M-2). |
| 3.3 | Exploratory isolation | **PASS with caveat** | M1/M5/bio are `EXPLORATORY`. But `biological.py:132-157` duplicates the `simulate_hold` loop (M-5). |
| 3.4 | No fabricated data | **FAIL** | Adapters raise correctly, but the milestone pipeline computes results from literals (H-4). |
| 4.1 | Animal-level permutation / sign-flip / Holm flag | **PASS with defect** | E: 24 arrangements, p_min 1/24, `family_can_reject` False for m ≥ 2. Invalid `alternative` gives p=0 (H-2). |
| 4.2 | Pair-level scope and ties | **PASS** | E: p identical to brute-force `scipy.spearmanr` (0.02400793650793651). MC batch bug (L-1). |
| 4.3 | EIG validation | **NEEDS_REVISION** | Passes at the tested point; biased at high information (M-6). |
| 5.1 | Disjoint refit splits | **PASS (function) / UNVERIFIED (refit)** | E on `_assert_disjoint_splits` alone; ±π alias gap (M-12). |
| 5.2 | Seed isolation | **PASS (I)** | Local `torch.Generator` at `:245`. Not executed (no torch). |
| 5.3 | Preregistration separation | **PASS** | §1 keeps the 18 development networks separate; seeds 3–5 are absent from the shipped `stage4d_params.npz`, as expected. |
| 6.1 | Facade wraps six modules; `use_sparse` normalisation | **NEEDS_REVISION** | Normalisation is correct (E: sparse = dense to 1.3e-15), but `run_trust` fails cross-fly (C-1). |
| 6.2 | Lockfile and provenance | **NEEDS_REVISION** | M-10. |

---

## 2. Verification of M1 and M5 (my proposals)

**M1 (E, `pE2.py`).**
- I ran `m1_finite_time_growth` on 6 networks × 6 targets = 36 pairs × 64 starts, using the ChessFly reverse-gather mapping.
- Maximum |Δ| against my archived `rho_theta.csv`: **8.9e-8** for ρ0_θ and **6.6e-8** for ρ_θ. These are float32-versus-float64 differences, and 0% of starts differ by more than 1e-6.
- Before re-sorting the rows by `argsort(θ)`, the differences were up to 2.3e-2. NeuroOS sorts by `mod(θ, 2π)`, the reference by `argsort(θ)`, so `start` indices are cyclically shifted (M-3).
- The z_θ formula was inspected at `exploratory_extensions.py:55`. It is correct, with T=200 full steps = 2T micro-steps.

**M5 (E, `pK.py` K1).**
- For fafb→fafb_buhmann at s=0.05, all 64 headings were valid.
- I compared `direct_displacement` with the exact all-mode linear recursion δh ← δh J² + α f(I+J) over 200 steps.
- Correlation was **0.99998**, the median ratio 1.011, and the max |difference| 0.41 rad against a range of 28.9 rad.
- The geometric sum S_T was checked against a 60-digit mpmath reference, with relative error ≤ 8e-8 for 1−λ² ≥ 1e-10 and 2e-5 at 1e-12.
- The convention is consistent: for λ→1, v_eff·T = direct displacement, so `follow_bump` over T steps does not double count.

**Spot-check of the H1/M5 science (E, `pF.py`).**
- 4 networks, 14 source→target pairs, s ∈ {0.02, 0.05}.
- "Truth" is a 200-step nonlinear simulation with the ChessFly lost definition.
- H1 median r was 0.810 at s=0.02 (slope 0.944) and 0.715 at s=0.05 (slope 0.928).
- M5 median r was 0.832 and 0.728, and corr(H1, M5) = 0.84.
- **8 of 28 pair-scale evaluations were invalid (H-3).**
- This is a 4-network subset and is not a replication of the confirmatory result. I make no claim about H3 or AUC from it.

---

## 3. CRITICAL

### C-1 — `run_trust` and the milestone gather the target matrix in the wrong direction; every cross-fly call fails
**Files:** `api/contracts.py:80-83`; `pipelines/fly_compass_milestone.py:52, 64-66`; contract text at `core/adapters.py:255-256`.

**Evidence (E, `pB.py`).**
- `run_trust("fafb","fafb_buhmann")` works (2.8 s).
- `run_trust("mcns","fafb")` raises `IndexError: index 433 is out of bounds for axis 0 with size 433`.
- `run_trust("fafb","banc")` raises `IndexError: index 426 … size 419`.
- `run_trust("hemibrain","mcns")` raises `ValueError: operands … (434,434) (409,1)`.
- All 3 cross-fly calls fail. The same-fly case is correct only because the map is the identity.

**Mathematics.**
- `load_transplant_map(source, target)` returns a **target→source** gather `m` of length n_tgt, with values in source index space. `transplant_params` uses it correctly (`g_tgt = g_src[m]`).
- To express the *target* connectome in *source* neuron order you need, for each source neuron i, the target neuron a(i). That is the reverse-pair gather `maps[target__source]`.
- ChessFly does exactly this (`confirm_h1_h3.py:61-69`: `target_in_source_order = transplant_indices(target, source)`).
- `W_tgt[np.ix_(m, m)]` instead indexes the *target* matrix with *source* indices. It has shape (n_tgt, n_tgt) and is then multiplied by `exp(p.g)[:, None]`, which has n_src rows.
- Because the archived A→B and B→A gathers are not inverses (`confirm_h1_h3.py:62-64`), even a size-matched case would be silently wrong.

**Fix.** Add `ChessFlyZipAdapter.load_target_in_source_order(source, target)`, returning `maps[f"{tgt_base}__{src_base}"]` with the same-fly identity. Use it in `run_trust` and the milestone. Assert `idx.shape == (n_src,)` and `idx.max() < n_tgt`.

**Regression tests.**
- For all 12 ordered cross-fly pairs, `run_trust` must run without error and `W_tgt_in_source.shape == (n_src, n_src)`.
- `m1_finite_time_growth` on the mapped matrix must equal the archived `rho_theta.csv` to 1e-6 (this is `pE2.py`).
- A mutation test: swapping `maps[tgt__src]` for `maps[src__tgt]` must fail.

### C-2 — `simulate_hold.bump_lost_mask` is not the ChessFly bump-loss label, but is exposed as `bump_lost_fraction`
**Files:** `twin/simulator.py:103-115`; `twin/biological.py:159-164` (same definition); `api/contracts.py:73`.

**Definitions.**
- ChessFly (`drift_check1.py:74-77`, `drift_check1b.py:48-72`): amplitude = **‖relu(h_EPG)‖** (activity norm), baseline = the **settled ring state**, label = ratio outside [0.5, 2] at any of the following 200 steps.
- NeuroOS: amplitude = **‖y‖ = ‖relu(h_EPG)·R + r‖**, which includes the readout offset r, and baseline = the amplitude at step `cue_steps−1`, i.e. immediately after the cue, before settling.

**Evidence (E, `pM.py`, 64 headings, 200 steps).**

| Config | NeuroOS `bump_lost_mask` | ChessFly-definition label |
|---|---|---|
| fafb, noise 0, scale 0.98 | 0.250 | 0.000 |
| hemibrain, noise 0.5, scale 1.0 | 0.547 | 0.000 |
| banc, noise 0.5, scale 1.02 | 0.719 | 0.078 |
| fafb, noise 0, scale 1.02 | 1.000 | 1.000 |

The windows also differ (from cue onset versus from the settled ring), so part of the gap is definitional. That is the point: this is a different quantity under the same name.

**Why it matters.**
- `MODULE_STATUS.md` marks NeuroTwin "Parity-Verified", but `verify_reference_parity` only checks `error_40`.
- The H1 test (`test_neurotrust.py:48-61`) re-implements the correct definition inline instead of calling `simulate_hold`, which is the symptom.
- Any H3/M1 label regenerated from NeuroOS simulations will be wrong.
- The mutation 0.5→0.05 in this threshold was not caught by any test (section 8).

**Fix.**
- Add `bump_lost_vs_settled_ring(ring, W_pert, bias, epg, horizon)` implementing the ChessFly definition.
- Rename the current field to `readout_amp_ratio_flag`.
- Record `bump_lost_definition` in `SimResult`.
- Have the API return both fields, labelled.

**Regression tests.**
- For the 8 configurations above, the new label must equal the ChessFly `simulate_relative` labels.
- The two definitions must be tested on a fixture where they differ, so the difference is asserted rather than assumed.

---

## 4. HIGH

### H-1 — The parity gate is `assert`-based and checks only `error_40`
`reproduce/manifest.py:105, 114, 126`, `:128`. Under `python -O` the gate is stripped (E, `pK.py` K6) and the function still returns `{"passed": True}`. Even when active, a failure raises `AssertionError` instead of returning a structured report. `bump_lost`, amplitude and `error_200` are never compared.
**Fix.** Collect `(key, got, expected, diff)` for all cases, then raise `ParityError`. Return `passed = all(diff <= tol)`. Add `bump_lost` and amplitude comparisons.
**Test.** Run the gate with a deliberately perturbed reference under `-O` (subprocess) and require a non-zero exit.

### H-2 — `exact_animal_label_permutation` returns p=0 for an unrecognised `alternative`
`experiment/design.py:194`. Only `"greater"` and `"less"` are handled; anything else leaves `exceed=0`. E: `"two-sided"` and `"Greater"` return `p_value=0.0` with `family_can_reject=True`. The sibling `exact_unordered_pair_permutation` validates (`:38-39`); this function does not.
**Fix.** Validate `alternative ∈ {"greater","less"}` and the dictionary keys up front. A missing pair currently raises a bare `KeyError`.
**Test.** `pytest.raises(ValueError)` for `"two-sided"`, `"Greater"` and an empty string.

### H-3 — H1 `valid` is all-or-nothing; one empty mask voids all 64 headings
`trust/slow_subspace.py:169-175, 198-199`. E (`pI.py`): for the `banc|seed 2` network, 2 of 26 ReLU masks (8 of 64 headings) have an empty slow subspace (largest |λ| = 0.9547). The result is `valid=False` and NaN for **all** headings, so 56 good headings are discarded. In `pF.py` this made 8 of 28 pair-scale evaluations invalid. ChessFly does not do this: with an empty subspace it silently returns speed 0 for those headings (`drift_check1b.py:88`), so coverage and denominators differ from the reference.
Also E: the number of slow modes per mask ranges 0–2 (banc seed 2), 1–2 (banc seed 0, mcns) and 2 (fafb, hemibrain). "Two near-neutral modes" is not universal.
**Fix.** Return `valid_heading` (bool per heading) and `valid_fraction`. Keep NaN only for invalid headings. Report coverage next to any r or AUC, with a policy `min_valid_fraction`. Do not bridge `follow_bump` across NaN knots silently.
**Test.** A network with one empty mask must still return finite speeds on the other masks, and `valid_fraction` must equal 56/64.

### H-4 — The milestone computes "results" from hard-coded literals
`pipelines/fly_compass_milestone.py:81-82, 85-110, 61`.
- `fly_effects = exact_fly_sign_flip(np.array([0.5, 0.4, 0.6, 0.55]))`.
- `tost = tost_equivalence_ci(np.array([-30.0, 5.0, 12.0, 28.0]))`.
- The EIG ranking uses invented outcome means (1.0, 3.5, 1.2, 1.3) and σ=0.4.
- `target_depth=141579` is a magic constant.

These are returned under `"experiment"` next to real results with `V3_AUDIT`/`EXPLORATORY` tags. `AGENTS.md:5` forbids "placeholder scientific results … or unverified numbers". The e2e assertion `eig_ranking[0] == "uniform_1pct"` (`test_milestone_e2e.py:13`) is true by construction.
**Fix.** Take effects and diffs as required arguments, or move the demo to `examples/` with an explicit `SYNTHETIC_DEMO` status. Derive `target_depth` from the BANC graph.
**Test.** The pipeline must raise `TypeError` when `effects` is omitted. Grep-style test: no `np.array([` numeric literals in `pipelines/`.

### H-5 — `jacobian_spectrum` averages moduli across states and so hides instability
`trust/slow_subspace.py:98-109`; rule at `AGENTS.md:19` ("always report raw |λ1|, |λ2| and flag |λ1|>1").
E (`pH.py` H3): with half the states having λ1²=1.69, the mean is 0.97 and `unstable_amplitude=False`. The mean also averages modes across states without tracking identity. `return_over_drift` takes `log(min(lam1, 1−1e-9))`, which gives ≈ −1e-9 when λ1 > 1, so the ratio is meaningless there.
**Fix.** Return per-state arrays plus `lam1_max`, `frac_unstable`, and `unstable_amplitude = lam1_max > 1`. Return NaN for `return_over_drift` when λ1 ≥ 1.
**Test.** The two-population example above must give `unstable_amplitude=True`.

### H-6 — `tost_equivalence_ci` is anti-conservative at the sample sizes used
`experiment/design.py:106-125`. A percentile bootstrap of the **median** with n=4 has only 35 distinct resamples.
E (`pG.py`, `pH.py`): coverage of the nominal 90% interval is **0.81** (300 simulations, N(0,10), n=4). With the true median exactly at ±15 the probability of declaring "equivalent" is **0.083** (nominal ≤ 0.05; 400 simulations). `tost_equivalence_ci([1.0])` returns `equivalent=True` (a degenerate CI). NaN or empty input returns False with only a RuntimeWarning.
**Fix.** Use a t-based 90% CI of the mean (df = n−1; t = 2.353 for n = 4) or an exact sign-flip equivalence test. Require n ≥ 3 and finite input, else return `valid=False`.
**Test.** A simulation test for coverage ≥ 0.88 at n=4, and `n=1` raising.

### H-7 — `predict_slow_subspace_drift` always returns `epistemic_tag = CONFIRMATORY_PASSED`
`trust/slow_subspace.py:209`. E (`pH.py`): `valid=False` (empty slow subspace) still returns `"CONFIRMATORY_PASSED"`. Confirmatory status belongs to a preregistered test on fresh seeds (`PREREGISTRATION_V3_PHASE3.md` §1), not to a function call. Every API consumer of `h1` inherits the wrong status.
**Fix.** Return `V3_AUDIT` or `EXPLORATORY` by default, and let the caller upgrade status after a preregistered evaluation. Never tag an invalid result `CONFIRMATORY_*`.
**Test.** `valid=False` must never yield a `CONFIRMATORY_*` tag.

---

## 5. MEDIUM

**M-1 FD verification is tautological, and the sensitivity is not validated against the true response.** `prioritizer.py:82-124`; `test_phase2_hardening.py:98-105`. `predict_slow_subspace_drift` is exactly linear in ΔW (J and P are frozen), so the central difference has no truncation error. E: `rel_error = 0.0` on 3 edges. The mutation that drops the (I+J) factor was caught, but only because it changes the numbers; a wrong theory that is still self-consistent would pass. E (`pJ.py`): against the true nonlinear 5-step finite difference, the analytic value has median ratio **0.88** (range 0.71–1.64) and Spearman **0.61** across the top-25 edges. `drift_sensitivity` is per unit effective weight, not per synapse count. Lines 52-54 raise `ValueError` on any invalid mask, unlike `predict_*` (inconsistent contract).
*Fix.* Add a nonlinear-FD benchmark with a stated tolerance; report sensitivity per synapse (∂W_ij/∂C_ij). Return flags instead of raising.

**M-2 `ring_geometry_metrics` requires ordered rows and its pass rule has false positives.** `causal/mechanisms.py:14-47`. E (`pK.py` K2): shuffling the rows of an ideal circle changes winding from 1.0 to 0.0. A two-point "ring" (two tight clusters) passes `ring_pc2_pass` (PC2 = 1.0, winding −1.0) while its H1 persistence is 2e-4. Ripser is not in the pass criterion (`:46`), and `h1_ratio` uses an arbitrary 1e-3 fallback (`:36`). `run_silencing_intervention` has a positive control only (no matched random-silencing control), and the ripser branch is skipped silently on ImportError.
*Fix.* Add H1 persistence to the criterion when ripser is available; sort or verify row order; add a size-matched random-ablation control.

**M-3 `settle_ring` returns rows in a different order from the reference.** `simulator.py:163` sorts by `mod(θ, 2π)`; ChessFly uses `argsort(θ)`. E: start-indexed joins against archived tables misalign (diffs up to 2.3e-2 until re-sorted). Winding is also computed on rows ordered by the decoded angle, which partly pre-sorts the data.
*Fix.* Add `order="reference"`, and return the original cue index as well.

**M-4 Weak-synapse stochastic model.** `twin/biological.py:135-141`. E (`pD.py`): six trials with the same heading have a decoded-angle spread of **0.0**, because one Bernoulli draw is shared across all trials. The draw is per edge rather than per synapse (a c-synapse edge should be Binomial(c, p)/(cp), whose variance falls with c). It is resampled every micro-step and applied to continuous rates. Each of these inflates or deflates variance differently from a release model.
*Fix.* Draw per trial and per synapse, or label the model "edge-level multiplicative noise".

**M-5 Duplicated simulation loops contradict `AGENTS.md:18`.** `biological.py:132-157`, `simulator.py:155` and `:283-287`, plus the inline copy in `test_neurotrust.py:51-61`. E: with defaults the bio simulator equals `simulate_hold` exactly (max diff 0.0), so they agree today, but no test locks that in. It also recomputes the spectral scaling with its own dense `eigvals` (`:111-112`).
*Fix.* One `advance(h, W, u)` kernel and an equivalence test.

**M-6 Nested-MC EIG is biased at high information, and its error does not shrink with outer samples.** `design.py:232-251`. E (`pG.py`): at n_eff=100, closed form 2.308 nats, `n_inner=200` gives bias **+0.17** (sd 0.09) and `n_inner=20` gives **+3.66**. The docstring's "n_inner ≥ 200" is not sufficient. The inner sample is shared across all outer draws, so sd is 0.037 / 0.014 / 0.0098 for 500 / 2,000 / 8,000 outer draws (expected ratio 2 from 2k to 8k, observed 1.4). At low information there is a persistent small negative bias (about −0.007 at M=2000).
*Fix.* Fresh inner draws per outer sample, with a bias bound ∝ e^{2·EIG}/M. Have `design_next_experiment` require M ≥ 20·e^{2·EIG}.

**M-7 Depth-matched noise floor.** `distances.py:128-151`. The floor compares two thinnings of the *same* parent graph, which are positively correlated and therefore understate independent reconstruction noise. `excess_mean` is biased upward and carries no interval. (Reasoned; not executed.) The test at `test_neurotrust.py:22-27` only checks excess > 0.

**M-8 `audit_release_diff` ignores neuron identity.** `prioritizer.py:131-139`. E (`pK.py` K4): a graph and its bodyId-permuted copy report 10 added and 10 removed edges with 0 shared. It only checks n_neurons and fly_id.
*Fix.* Align on `bodyId`, report neurons present in one release only.

**M-9 DANDI extraction.** `twin/dandi.py`. (a) `pb_angles` hard-codes a 15/8 winding that is periodic every 8 ROIs only for n_rois=16 (E: 18 ROIs give a period of 9.07). (b) All-zero frames yield phase 0 and amplitude 0 instead of NaN (`:36-38`). (c) A NaN poisons everything after it: `np.unwrap` leaves 40 of 100 samples finite after one NaN (E K5, `:65`). (d) The FWHM is in index units × 360/n and assumes uniform spacing.
*Fix.* Validate n_rois or make it a parameter; return NaN for zero-sum frames; mask and interpolate short NaN runs; unwrap segment-wise.

**M-10 Provenance and the lockfile.** `reproduce/manifest.py:17-28, 54-58`; `api/contracts.py:122`; `requirements.lock.txt`. The manifest has a short git SHA with no dirty-tree flag, and no Python/numpy/scipy versions or platform. Input hashes exist only if the caller passes them (the API passes the literal string `"46_cases"`). `repo_root=references_dir.parent` is not the repo root in general. E: `save_manifest` raises `TypeError` for `np.int64` metrics. `ProvenanceManifest` is `frozen` but its dicts are mutable. The lockfile pins `torch==2.11.0+cu128` on Windows with no hashes, so it cannot reproduce a Linux or macOS deployment.
*Fix.* Capture `git status --porcelain`, full SHA, `sys.version`, package versions, platform, and SHA-256 of every input file. Use a JSON encoder with a numpy default. Generate per-platform lockfiles with `--require-hashes`.

**M-11 API architecture and scalability.** `api/contracts.py`.
- No request validation or schema: `SimulationRequest` accepts any values, and errors surface as raw `IndexError`, `KeyError` or `AssertionError`.
- No response schema or version; `run_twin` stamps `ESTABLISHED_V2` on any request, though only 46 cases are parity-checked.
- Each call reloads the zip: `run_trust` makes 5 `load_graph` calls and `run_proof` makes 3.
- `signed_normalized_matrix` (`core/contracts.py:69-76`) recomputes a dense eigenvalue decomposition every call. E: 0.055 s at n=433, but dense `eigvals` takes 0.6 s at n=1000, 3.3 s at n=2000, and 23.9 s at n=4000. ARPACK `eigs(k=1)` gave the same radius (813.6030047185747 vs …809) in 0.055 s.
- `.toarray()` is used throughout (`distances.py`, `prioritizer.py`), and `use_sparse=True` (default) converts a dense matrix to CSR with no benefit.
- Verdict: fine for ≤ ~1,000-neuron subnetworks; unsuitable for full connectomes.
*Fix.* Pydantic request/response models, an error taxonomy, an LRU cache keyed by file checksum, `cached_property` for W0, and ARPACK for the radius.

**M-12 Refit robustness (I, torch unavailable).** `simulator.py:198-345`.
- If every restart diverges, `best_delta` stays zero and the function returns `V3_AUDIT` parameters with `best_val_error=inf` and no exception (`:272, 315-319`).
- Protocols `"orig"` and `"long"` execute identical code (`:270, 298`).
- `import torch` precedes validation (`:236` vs `:240-242`).
- `_assert_disjoint_splits` treats −π and +π, or x and x+2π, as disjoint (E, `pH.py` H6), and checks only exact value equality, not proximity.
- Training loss includes the cue steps (`:307-309`), while evaluation uses post-cue steps only (`:294`). Training is float32 against float64 elsewhere.
*Fix.* Raise `RuntimeError` if no restart is finite. Validate before importing torch. Compare headings modulo 2π with a minimum gap.

**M-13 Test-suite quality (E).** 81% line coverage was measured with 6 tests failing (simulator 53%, manifest 34% because refit and parity could not run). Mutation check (section 8): 4 of 8 mutants survived. Further problems:
- The M1/M5 test (`test_phase3_intelligence.py:47-75`) asserts finiteness and `effective_speed == direct/200`, which is a tautology.
- The AUC test replays CSV columns and validates arithmetic only; the archive it needs is not in the zip.
- The H1 test uses one network and one pair, asserts r > 0.8 but not the slope criterion.
- No test calls any cross-fly API path.
- Even with the ChessFly data supplied, 6 of 39 tests fail on the shipped zip, and the parity gate cannot run, so the headline "Parity-Verified" claim is unverifiable by a third party.

**M-14 `load_stage4d_params` uses `allow_pickle=True`.** `adapters.py:276`. E: the file loads with `allow_pickle=False` (float32 arrays plus `<U28` strings), so the flag is unnecessary and permits arbitrary code execution from a tampered `.npz`. Also, `matches[0]` (`:284`) silently picks the first match and `[:n]` slices (`:290-295`) truncate silently.
*Fix.* `allow_pickle=False`, and raise on multiple matches.

**M-15 M5 scope.** `exploratory_extensions.py:117-183`. The projector keeps only |λ| > 0.97, so modes with S_T up to about 17 (λ ≈ 0.97) and the "leaky" regime are dropped; the "pinned" label covers 0.97 < |λ| < 0.9999. Per-mode contributions are not returned. The linear prediction reaches 28.9 rad (E), far beyond its validity range, with no saturation or validity flag.
*Fix.* Return per-mode contributions and the dropped-mode bound; flag predictions with |Δθ| > π/2.

---

## 6. LOW

- **L-1** `design.py:66-69`: `b = min(batch_size, n_perm)` inside `range(0, n_perm, batch_size)` draws more than 20,000 permutations when batch_size does not divide n_perm. E: `batch_size=7000` gives p = **1.05** for a perfectly ordered pair. Fix the last-batch size. Test with batch_size ∈ {7000, 30000}.
- **L-2** `simulator.py:14`: the docstring says [−π, π) but `np.angle` returns (−π, π] (E: `wrap_angle(π) = π`).
- **L-3** `design.py:226-228`: `hierarchical_fly_eig` raises ZeroDivisionError for n_flies=0, networks_per_fly=0 or tau_fly=0 (E). tau_fly=0 should return an infinite ceiling.
- **L-4** `exploratory_extensions.py:204`: `non_normal_diagnostics(max_steps=0)` raises on `max()` of an empty dict (E).
- **L-5** `exploratory_extensions.py:61, 68-72`: Γ_T takes the max over 10 sampled k, not all k ≤ T, and costs T·n³. Use repeated squaring or the full sequence. On my test matrix the peak lay on a sampled k, so the practical error was 0, but the docstring promises more.
- **L-6** `design.py:93`: `exact_fly_sign_flip` enumerates 2^K signs (K=22 took 3.4 s; K≈30 would exhaust memory).
- **L-7** `slow_subspace.py:23, 39-41`: a NaN Jacobian gives a raw `LinAlgError` from `cond` with `check_finite=False`. Check finiteness first.
- **L-8** `design.py:128-162`: `expected_information_gain` returns no Monte-Carlo standard error and uses non-common random numbers across experiments. The estimator itself is accurate (E: 0.3383 vs exact MI 0.3368 at n_mc=20,000).
- **L-9** `core/contracts.py:55`: the EPG mask includes the 4–5 `EPGt` neurons. This matches ChessFly's regex (`drift_check1.py:59`) but is a biological assumption that should be documented.
- **L-10** `exploratory_extensions.py:255`: `perturbation_specificity_control` assumes arrays aligned by start index across targets; unequal lengths give a broadcast error (E).
- **L-11** `distances.py:28-30`: angles come from the *unscaled* top-2 eigenvectors, which warps angle when the two eigenvalues differ. It matches the v2 CSV to 5e-5 (test passes), so this is a scientific caveat, not a parity bug.
- **L-12** `PREREGISTRATION_V3_PHASE3.md` §2-3: a "paired cluster-bootstrap ΔAUC 95% CI" with 4 flies has 35 distinct resamples (the reference H3 CI already shows `valid_bootstraps < 2000`). Use a leave-one-fly-out permutation instead.

---

## 7. Biological and statistical assumptions, summarised

- **Model scope.** A piecewise-affine leaky ReLU network. The analytic Jacobian (1−α)I + αDW is exact between kinks, which is why M1, M5 and H1 are mathematically well-posed. The model has no spiking, no synaptic dynamics and no neuromodulation, and gain is a presynaptic log-scale only.
- **In-silico causality** is correctly tagged, but ablations are single runs with no null distribution (M-2).
- **Stochastic release** shares one draw across trials (M-4).
- **Inference.** Animal-level exact tests are correct as implemented (E: 1/16 and 1/24 attainable minima, Holm flag correct for m ≥ 2). The equivalence test is the weak point (H-6). Pair-level tests are honestly labelled "conditional sensitivity".
- **Leakage.** Preregistration separation is sound. Within refit, selection uses validation and the test set is touched once (I). Heading-split disjointness is by value only (M-12).

---

## 8. What was executed versus inspected

**Executed.**
- Full pytest suite, 39 tests: 33 passed, 6 failed. Failures: 3 need `reference.json` (parity, milestone e2e, API facade), 2 need torch, 1 needs the review archive. With my archive supplied, the AUC test passes and the count is 34 passed / 5 failed.
- Coverage: 81% (1,462 statements). Per module: api 59%, manifest 34%, simulator 53%, exploratory_extensions 86%, design 89%, slow_subspace 93%.
- 8-mutant mutation check on copies, with 6 tests deselected (the 5 unrunnable ones plus the MSD test, which shares a file with them):
  - **Killed (4):** drop the second micro-step term (I+J) in the H1 push; drop the same term in the edge sensitivity (`fd_sens`); `effective_speed = direct` (the tautological assertion); sign-flip `>=` → `>`.
  - **Survived (4):** bump-loss threshold 0.5 → 0.05; M1 factor 2T → T; M5 denominator (1−λ²) → (1+λ²); MC permutation last-batch bug.
- 14 probe scripts (`pA`–`pM`, with `pE2` a rerun of `pE`): graph sizes and map semantics, API cross-fly calls, bump-loss definitions, dense/sparse and bio-simulator parity, M1 reproduction (2,304 values), H1/M5 vs nonlinear truth, statistics and EIG, edge cases, FD vs true nonlinear response, scalability, DANDI, serialisation, EPGt membership.
- `wiring_map_distance` parity against `difference_decomposition.csv` (test passes at 5e-5), and `test_fixa_depth_matched_distance_positive_excess`.

**Inspected only.**
- `refit_cell_type_gains` (torch missing): seed isolation, the all-diverged fallback and protocol equivalence.
- The depth-matched noise-floor bias (M-7).
- `NWBPhysiologyAdapter`, real DANDI data (no file available).

**Could not be verified.**
- **The 46-case `reference.json` parity gate.** `references/` is not in the zip. My scratch layout from the ChessFly clone contains `hd_networks_all.zip` and `stage4d_params.npz` but no ConnectomeTwin `reference.json`, `maps.json` or per-version JSON. The "Parity-Verified" status of NeuroTwin, NeuroReproduce and the API is therefore unconfirmed by me.
- Fresh-seed confirmation (seeds 3–5 do not exist yet).
- The pinned lockfile environment (Windows, Python 3.12.10, CUDA torch).

---

## 9. Required actions before release, in order

1. **C-1, C-2** — fix the mapping direction and the bump-loss label; add the regression tests above.
2. **H-1** — make the parity gate non-assert, structured, and cover `bump_lost`/amplitude. Supply `reference.json` in the review package and re-run all 46 cases.
3. **H-7, H-4, H-5, H-3, H-2, H-6** — tags, fabricated demo inputs, instability reporting, per-heading validity, input validation, a valid equivalence test.
4. M-1, M-10, M-11, M-13, M-14 — then the remaining MEDIUM items.
5. Make the package self-contained: include `references/` (or a data manifest with hashes), the external-review archive, and a per-platform hashed lockfile.
6. Re-run this audit's probe scripts as CI regression tests; they already encode most of the failing cases.

**Backend API development:** start the infrastructure (schemas, validation, caching, job model, error taxonomy) now. Gate each scientific endpoint on its fix: `run_trust` on C-1; any endpoint returning `bump_lost_fraction` on C-2; anything surfacing `h1` on H-3 and H-7; any equivalence or permutation result on H-2 and H-6.
