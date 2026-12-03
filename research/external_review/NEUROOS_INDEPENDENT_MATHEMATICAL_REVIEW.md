# NeuroOS / ChessFly — Independent Mathematical Review

**Reviewer role:** independent mathematical researcher and critical scientific-software reviewer
**Date:** 3 December 2026
**Code reviewed:** `donti507/chessfly` @ `4acc80a` (`new_study/`), shallow clone, read-only
**Project docs reviewed:** `HANDOFF_v3.md`, `RESEARCH_AUDIT.md`, `RESEARCH_DECISION_LOG.md`, `LITERATURE_NOVELTY_MATRIX.md`
**Source code modified:** none (`git status` clean after all runs; bytecode writing disabled; all analysis scripts live outside the repo)

---

## 0. Scope, provenance, and what I could not do

### 0.1 Three things you should know first

1. **The three review files you named do not exist where I could look.** `CLAUDE_REVIEW_TASKS.md`, `MATHEMATICAL_VERIFICATION.md` and `SCIENTIFIC_AUDIT.md` are not in the project (4 docs) and not in the repository at `4acc80a`. The string "NeuroOS" appears nowhere in either. I therefore treated **NeuroOS = the ChessFly / compass-connectome code base** (the only thing the project contains) and could not read the original wording of the "six mathematical review tasks".
2. **My six tasks are inferred from your emphasis list.** If your `CLAUDE_REVIEW_TASKS.md` defines them differently, the evidence below still stands but the task labels may not line up.

   | Task | Your emphasis item(s) | Section |
   |---|---|---|
   | T1 | Discrete-time dynamics and stability; non-normal Jacobians; conditioning of slow-subspace projection | 3 |
   | T2 | Analytical derivatives vs finite differences | 4 |
   | T3 | Nonlinear bump-loss prediction | 5 |
   | T4 | Dependence-aware statistical inference | 6 |
   | T5 | Bayesian expected information gain | 7 |
   | T6 | Training/evaluation leakage; reproducibility; claim boundaries | 8 |
   | + | Alternatives to failed H2/H3 | 9–10 |

3. **Bayesian expected information gain (EIG) is not implemented anywhere** in the repo or project docs (grep for `EIG`, `information gain`, `bayes`, `mutual info` finds nothing relevant). Section 7 is therefore a specification plus sanity checks, not a review of existing code.

### 0.2 What I actually ran

I extracted the shipped networks (`hd_networks_all.zip`) into a scratch directory and re-used the repo's own functions (`drift_check1.load_wirings/settle_ring`, `confirm_h1_h3.load_maps/target_in_source_order`) unchanged, with only the data directory re-pointed. All scripts, inputs and outputs are in the companion zip (Appendix A). Environment: Python 3.13, NumPy 2.5.3, SciPy 1.18.1, pandas 3.0.5.

**Not done:** no retraining; no re-run of Fix A–C or of the H2 refit pipeline (I analysed the archived outputs `confirm_h2.csv`, `confirm_h1_h3.csv`); no GPU code executed; no external literature re-verified; Zenodo deposit not inspected. Where I re-computed something, I say so.

### 0.3 Evidence labels

| Label | Meaning |
|---|---|
| **[RUN]** | I computed it here, from the repo's networks/outputs |
| **[CODE]** | Read directly from source |
| **[DERIVED]** | Follows by algebra from the model as coded; not numerically checked |
| **[DOCS]** | Taken from project docs, not re-computed |
| **[EXPLORATORY]** | Computed post hoc on the same data the confirmatory tests used; **must not be reported as confirmation** |
| **[PROPOSAL]** | A method or criterion I am suggesting |

---

## 1. Executive summary

### 1.1 Verdicts by task

| Task | Verdict | One-line reason |
|---|---|---|
| T1 Dynamics / stability / conditioning | **Mixed; two premises corrected** | The slow-subspace *projector* is numerically well-conditioned (‖P‖₂ ≈ 1.9). The check-1 failure was a **rank** error (two near-degenerate modes), not ill-conditioning. The real hazard is **non-normality**: typical transient amplification (≈2.0×) equals the bump-loss threshold (2×). |
| T2 Derivatives vs finite differences | **Pass, with one structural caveat** | Analytic micro-step Jacobian matches central differences to ≈10⁻⁸ [RUN]. First-order response error grows ∝ ε as it should. The frozen-state linearisation has an **error floor** that does not vanish as ε→0. |
| T3 Bump-loss prediction (H3) | **H3 failure is partly a calibration artefact; the 0.70 criterion was not decisive** | Pooled AUC 0.675 (CI 0.55–0.81 contains 0.70). Within-network AUC is already 0.84. Referencing ρ to the network's own unperturbed value and resolving by start heading gives 0.81 [EXPLORATORY]. |
| T4 Dependence-aware inference | **Needs repair** | The SAP's confirmatory family **cannot reject at any data**: minimum attainable p = 1/24 = 0.042 > Holm threshold 0.0167. H1's r ≥ 0.8 is not perturbation-specific. |
| T5 Bayesian EIG | **Absent** | Specification and verified closed forms provided; pseudo-replication would inflate EIG ≈ 4.8× (1.67 vs 0.35 nats). |
| T6 Leakage / reproducibility / claims | **No train–test heading leakage found; tuning-set reuse and tolerance gaps found** | Re-simulation reproduces all 6,912 confirmatory bump-loss labels exactly. Hyper-parameters were tuned on the same 18 networks used for confirmation. |

### 1.2 Ten findings that change what you should do (ranked by consequence)

1. **The model is exactly piecewise-affine** (§2). Linearisation error is therefore *only* mask switching plus base-state motion — not generic nonlinearity. This gives a sharp, testable account of when the theory should and should not work, and it reframes "nonlinear bump loss" as a switched-system problem.
2. **The SAP's Holm family is unrejectable by construction** (§6.2). Fix before any further confirmatory claim.
3. **H1's r = 0.84 is only partly specific to the perturbation.** Predictions for the *wrong* target (same source network) give median r = 0.62; 34% of mismatched pairs still exceed the 0.80 criterion [RUN]. The cluster-bootstrap CI for the median matched r is [0.80, 0.90], so the criterion is met at its lower edge.
4. **"s = 0.02 is a small perturbation" is not supported** (§3.5). Median α·s·‖ΔW‖₂ / (spectral gap) = 0.99; 50% of units exceed 1. Median ‖ΔW‖₂/‖W‖₂ = 0.84, and median RMS 200-step drift is 1.58 rad (≈ 91°).
5. **ρ > 1 is not instability at this horizon** (§3.7, §5). Among starts whose unperturbed bump survives 200 steps, 71% have unperturbed local ρ > 1 (typically ≈1.0005, i.e. ×1.2 growth over the horizon). Absolute ρ_max is the wrong object; the baseline-referenced, start-resolved version Δρ_θ reaches AUC 0.81 [EXPLORATORY].
6. **H2 compares unlike quantities** (§9.1): a source-ring *endpoint* drift prediction against the refit network's *time-averaged absolute error*, which is censored near chance (90°) when the bump is lost. A hurdle model is the natural fix.
7. **No tested early-warning predictor generalises across flies** (§5.3). 20-step features reach AUC 0.92 for two held-out flies and 0.36 for another. Treat "empirical risk prediction" as a baseline to beat, not a solution.
8. **The first-order amplitude-response predictor fails** (AUC 0.547, CI 0.38–0.70) [RUN]. Do not revive it at s = 0.05.
9. **Constant-speed extrapolation mis-scales drift for near-marginal rings** (§3.4). Using the exact finite geometric sum changes the 200-step response by +11% at λ = 1.0005 and ×15 at λ = 1.0105 [DERIVED, arithmetic checked].
10. **Numerical determinism is not a problem.** float32 vs float64 control trajectories differ by ≤ 0.004°; 10⁻⁷ relative state noise changes nothing [RUN]. I raised this hypothesis and it was refuted.

---

## 2. The model as a mathematical object

### 2.1 Definition [CODE]

Row-vector convention, α = ½, φ = ReLU, two micro-steps per step:

$$h_{m+1} = (1-\alpha)\,h_m + \alpha\big(\varphi(h_m)\,W + u\big),\qquad W_{ij}=W^0_{ij}\,e^{g_i}.$$

The cue drives `u_cue` for 5 steps, then a constant bias. The Jacobian on an activation mask $D=\mathrm{diag}(\mathbf 1[h>0])$ is

$$J_D=(1-\alpha)I+\alpha\,D\,W,\qquad \delta h_{m+1}=\delta h_m\,J_D .$$

### 2.2 Structural facts

**(a) Piecewise-affine (PWA) and continuous.** On a fixed mask the map is affine: $h'=hJ_D+\alpha u$. ReLU is continuous, so the global map is continuous with kinks on $\{h_i=0\}$. Consequence: **the analytic Jacobian is the exact derivative away from kinks**; there is no higher-order Taylor remainder inside a mask region.

**(b) Fixed points.** In region D: $h^*(I-DW)=u$. A continuum of fixed points (a line segment) exists in D iff $I-DW$ is singular and $u$ is orthogonal to its right null space; the segment direction $t_D$ is the **left null vector**, i.e. a left eigenvector of $DW$ with eigenvalue 1. A ring is a union of such segments joined continuously across kinks, so it needs $\det(I-D_kW)=0$ for *every* mask $D_k$ visited — a codimension-many condition. **An exact continuous ring is non-generic under arbitrary parameter change**; trained networks have a *slow manifold* with $|\lambda_1-1|\sim10^{-4}$–$10^{-2}$ and residual motion, not an exact ring. [RUN: settled-state fixed-point residual median 1.1×10⁻⁴, max 1.6×10⁻² of ‖h‖ per step.]

**(c) Euler discretisation.** The recursion is forward Euler for $\tau\dot h=-h+\varphi(h)W+u$ with $\Delta t/\tau=\tfrac12$. Fixed points and the neutral-mode condition ($\mu=1$ for an eigenvalue μ of $DW$) are identical to the ODE's. **Stability and transients are not**: the map is stable iff $|1-\alpha+\alpha\mu|<1$, i.e. μ in a disc of radius 2 centred at −1, which excludes some Re μ < 1 eigenvalues with large |Im μ|. The cutoff $|\lambda|>0.97$ therefore also admits lightly damped *oscillatory* modes. Moreover "step" has no stated physical duration, so converting drift per step to rad²/s (to compare with the fly diffusion constant D) requires an explicit τ and Δt. This is a claim-boundary issue (§8.3).

**(d) Homogeneity is broken by the bias.** With $u\neq0$ the map is not positively 1-homogeneous, so amplitude is not a free scale; bump amplitude is a genuine state variable (the maximum |h| across networks spans 1.7 to 1.8×10⁴ [RUN], so absolute amplitude carries no meaning across networks — only ratios do).

---

## 3. Task 1 — Discrete-time dynamics, stability, non-normal Jacobians, slow-subspace conditioning

### 3.1 What the frozen method does [CODE: `drift_check1b.py`, `drift_check1c.py`]

1. Settle 64 cued headings for 300 steps; sort by decoded heading.
2. For each distinct mask, build $J_D$, eigendecompose, keep $|\lambda|>0.97$, form the oblique projector $P=V(U^HV)^{-1}U^H$.
3. Local speed: accumulate $\sum_{k<5}(J^2)^k g$ (g = angle-readout gradient), project, contract with the two-micro-step push $\alpha f(I+J)$, divide by 5.
4. "Follow the bump": integrate $\dot\theta=v(\theta)$ for 200 Euler steps on the interpolated speed field.
5. Bump-loss score: spectral radius of the *perturbed* masked Jacobian, **maximum over the 64 ring states** (one scalar per perturbation).

### 3.2 Measured spectra (18 screened clean networks; per-network median over up to 6 evenly spaced distinct masks of each ring, not all 64 states) [RUN]

| Quantity | Median | Range over networks |
|---|---|---|
| Number of modes with \|λ\| > 0.97 | **2** (every mask, every network) | — |
| Largest \|λ\| | 1.0005 | 0.9988 – 1.0105 |
| Second \|λ\| | 0.999 | 0.9865 – 1.0058 |
| Third \|λ\| (first non-slow) | 0.885 | 0.719 – 0.959 |
| **Spectral gap 1 − \|λ₃\|** | **0.115** | 0.041 – 0.281 |
| **Projector norm ‖P‖₂** | **1.86** | 1.54 – 3.05 (per-mask max 3.25) |
| κ(UᴴV) | 1.11 | 1.00 – 1.29 (per-mask max 1.90) |
| Eigenvalue condition number, worse slow mode | 1.98 | 1.64 – 6.74 |
| ‖J‖₂ | 1.80 | 1.36 – 5.62 |
| Henrici departure from normality (fraction of ‖J‖_F) | 0.28 | 0.17 – 0.59 |
| max over n ∈ {1,2,3,5,8,12,20,40} of ‖J^{2n}‖₂ | **2.04** | 1.78 – 5.58 (single mask up to 27.3, `fafb\|2`) |

### 3.3 Finding T1-A: the slow-subspace projection is not ill-conditioned; the failure of check 1 was a rank error

The docs attribute check-1's failure partly to an "ill-conditioned slow-subspace projection". The numbers do not support numerical ill-conditioning: the two-dimensional spectral projector has median norm 1.86 and κ(UᴴV) ≈ 1.1. What *is* true is that λ₁ ≈ λ₂ ≈ 1, so **a rank-one projection discards half the slow dynamics** — an under-specification, not a conditioning problem. The only network where an *individual* eigenpair is poorly conditioned is `fafb_buhmann|2` (condition number 6.7; λ₁ = 1.0105, λ₂ = 1.0058 are close). The right language for the paper is: *"the slow dynamics are two-dimensional with a spectral gap of ≈0.1; we project onto the Riesz subspace rather than a single eigenpair."*

Two caveats on that reading. First, two networks sit close to the 0.97 cutoff (|λ₃| = 0.951 for `hemibrain|0`, 0.959 for `fafb_buhmann|2`), so the cutoff is not robustly inside the gap everywhere; a gap-based rule ("keep modes above the largest relative drop in |λ|") is safer. Second, the modulus cutoff does not distinguish a neutral real mode from a lightly damped oscillatory pair.

### 3.4 Finding T1-B: constant-speed extrapolation is the wrong finite-time operator [DERIVED]

With constant forcing, the exact slow-mode contribution to the angle change after n steps is the geometric sum

$$S_n(\lambda^2)=\sum_{k=0}^{n-1}\lambda^{2k}=\frac{1-\lambda^{2n}}{1-\lambda^{2}},\qquad S_n\to n\ \text{as}\ \lambda\to1,$$

whereas the frozen method measures the 5-step average and extrapolates linearly to 200 steps. The ratio $S_{200}/200$ (arithmetic checked):

| λ (micro-step) | S₂₀₀ / 200 | Reading |
|---|---|---|
| 0.999 | 0.83 | constant-speed over-predicts by 21% |
| 1.0005 (median network) | 1.11 | under-predicts by 10% |
| 1.0105 (`fafb_buhmann\|2`) | **15.2** | under-predicts ×15; mode is exponentially unstable |

A related defect sits in the *amplitude score* (`amplitude_response`): it divides by |1−λ| (a micro-step quantity) while multiplying a two-micro-step push whose per-step propagator is λ², so the matching static resolvent would be 1/(1−λ²) ≈ 1/(2|1−λ|); it also uses an infinite-horizon resolvent where a 200-step sum is required, and discards the sign of 1−λ. Comparing the factor the code uses, 1/|1−λ|, with the correct finite 200-step sum S₂₀₀: λ = 0.999 gives 1000 vs 165 (≈6× too large); λ = 1.0005 gives 2000 vs 221 (≈9× too large); λ = 1.0105 gives 95 vs 3043 (≈32× too small). This is a plausible, **untested** contributor to the weak amplitude-score AUC (0.57–0.64); I did not re-run that score.

**Fix (no new theory):** replace the 5-step-average speed by the mode-resolved exact sum $\sum_i S_n(\lambda_i^2)\,(p\,r_i)(\ell_i\,g)$ over the slow modes. Cost is unchanged (one eigendecomposition per mask).

### 3.5 Finding T1-C: "small perturbation" is not established at s = 0.02 [RUN]

The standard justification for a slow-manifold reduction (Fenichel-type persistence) needs the perturbation to be small *relative to the normal-hyperbolicity gap*. With the real ΔW from the confirmatory runs (108 source-network × target units):

| Quantity | Median | 25% – 75% |
|---|---|---|
| ‖ΔW‖₂ / ‖W‖₂ at s = 1 | **0.84** | 0.69 – 0.98 |
| α·s·‖ΔW‖₂ / (1−\|λ₃\|), s = 0.01 | 0.50 | 0.19 – 0.68 |
| same, **s = 0.02 (primary)** | **0.99** | 0.37 – 1.36 |
| same, s = 0.05 | 2.48 | 0.93 – 3.41 |
| same, s = 1 | 49.6 | 18.6 – 68.2 |

The share with ratio > 1 is 50% at s = 0.02, 71% at s = 0.05 and 98% at s = 1. The operator-norm criterion is conservative, and H1 clearly works better than it implies (r = 0.84), so the right statement is: **H1 shows empirical validity of the first-order drift model beyond the regime a norm-based persistence argument can certify, not that it sits inside that regime.** Two further points:

* Real reconstruction differences have ‖ΔW‖₂ comparable to ‖W‖₂ (these maps include neuron-correspondence error, which inflates the norm). H1 tests 2% of that difference. The headline reading "the theory predicts drift on real reconstruction differences" should be phrased "…on 2% of real reconstruction differences".
* Median RMS observed 200-step drift at s = 0.02 is **1.58 rad (≈91°)**. A heading change of that size is not small, and Pearson r on *wrapped* angle differences in (−π, π] is distorted whenever values straddle ±π. Use a circular correlation (e.g. Jammalamadaka–SenGupta) or compare unwrapped displacement as a sensitivity.

### 3.6 Finding T1-D: Fenichel's theorem does not directly cover this system [DERIVED]

Persistence of a normally hyperbolic invariant manifold requires a *C¹* manifold. The ring here is only C⁰ (polygonal, with corners where masks change), and the map is only piecewise smooth. Piecewise-smooth versions exist but need transversality at the switching surfaces, which is not verified. So: the first-order projection formula is a well-motivated **heuristic with empirical support**, not an implication of a theorem. The paper should not say "the theory guarantees…".

### 3.7 Finding T1-E: non-normality sets the scale of the bump-loss event [RUN]

Median worst-case transient amplification is ≈2.04 and median ‖J‖₂ is 1.80 while the median spectral radius is 1.0005. The bump-loss criterion is an amplitude ratio outside [½, 2]. **Transient (non-asymptotic) growth of the same size as the loss threshold means ρ alone cannot be the right stability index.** Relevant non-normal diagnostics, in order of cost: ‖J^n‖₂ for the n of interest (SVD, O(n³)), the numerical abscissa ω(J) (symmetric eigenproblem), ε-pseudospectral radius, and the Kreiss constant (Kreiss matrix theorem: K(J) ≤ sup‖Jⁿ‖ ≤ e·N·K(J)).

Direct evidence that ρ > 1 is not instability at this horizon: among the 6,630 starts whose unperturbed bump survives all 200 steps, **71% have an unperturbed local ρ_θ > 1 [RUN]**. Under the s = 0.05 perturbation, 23% of those starts lose the bump versus 17% of starts with ρ₀,θ ≤ 1 — a weak difference. The reason is simply horizon: a mode with ρ = 1.0005 grows ×1.22 over 400 micro-steps; ρ = 1.002 ×2.2; ρ = 1.0105 ×65; ρ = 1.0343 ×7×10⁵ (`fafb|2`). The right predictor is **growth over the horizon relative to the loss threshold**, i.e. $2T\ln\rho_\theta$ compared with $\ln 2$, not $\rho\gtrless1$.

---

## 4. Task 2 — Analytical derivatives vs finite differences

### 4.1 Micro-step Jacobian [RUN]

Central differences (step 10⁻⁷, float64) of the one-micro-step map against $J_D=(1-\alpha)I+\alpha DW$, 18 networks × 3 ring states × 8 random directions (54 states):

| Statistic | Value |
|---|---|
| Relative error, median / max | **1×10⁻⁸ / 4×10⁻⁸** |
| Distance of the nearest active unit to its kink, min \|hᵢ\| over hᵢ ≠ 0: median / minimum | 2.7×10⁻⁴ / **1.7×10⁻⁶** |

Agreement to FD precision is expected for a PWA map and confirms that the code's `jacobian = (1-α)I + α·active[:,None]·W` has the right orientation (row convention, mask on rows). **The analytic Jacobian is correct.**

### 4.2 First-order response (the quantity the drift theory actually uses) [RUN]

Cell-type log-gain noise of size ε; frozen-state linear prediction versus the *actual* baseline-subtracted nonlinear response in float64; 5 networks × 3 states; relative error of the state change, median [max]:

| ε | 5 steps | 20 steps | median # of mask flips (20 steps) |
|---|---|---|---|
| 10⁻⁶ | 6.0×10⁻⁴ [0.31] | 2.8×10⁻³ [0.99] | 0 |
| 10⁻³ | 2.0×10⁻³ [0.05] | 8.7×10⁻³ [0.17] | 0 |
| 10⁻² | 1.9×10⁻² [0.07] | 7.5×10⁻² [0.15] | 2 |
| 10⁻¹ | 0.165 [0.21] | 0.57 [1.00] | 22 |

Two readings:

* **Scaling is right.** Between ε = 10⁻³ and 10⁻¹ the relative error grows ≈ ∝ ε (5-step: ×84 for ×100), as expected when the absolute error is O(ε²) from mask flips. Mask flips first appear at ε ≈ 3×10⁻³.
* **There is a non-vanishing floor** (≈6×10⁻⁴ at 5 steps, ≈3×10⁻³ at 20 steps, worst case up to 0.31/0.99) as ε → 0. A true derivative along the unperturbed trajectory would give zero. The floor arises because the frozen-state linearisation holds both the mask and $\varphi(h)$ at the *initial* ring state, whereas the unperturbed trajectory itself moves (fixed-point residual 10⁻⁴–10⁻²) and some units sit within 10⁻⁶ of a kink. **The method is a quasi-static approximation about an almost-fixed ring state, and its accuracy is bounded by how stationary the base state is.** That is an assumption to state, with the floor reported.

### 4.3 Missing tests I recommend adding (cheap)

1. **Unit test for the Jacobian** (central-difference vs analytic, tolerance 10⁻⁶ relative, on 3 states per fixture network).
2. **Convergence-rate test**: log–log slope of relative error vs ε in [10⁻³, 10⁻¹] must lie in [0.8, 1.2]; floor at ε = 10⁻⁶ must be < 10⁻². A regression in either flags a bug in `local_predictions`.
3. **Kink-margin report**: per ring state, the number of active units with 0 < hᵢ < 10⁻³·max(h). (Median 1, mean 1.9, max 61 across 144 sampled states [RUN].) States with large counts are where mask-based quantities (eigenvectors, ρ) are discontinuous.
4. **Quasi-static check**: ‖adv(h*) − h*‖/‖h*‖ per ring state, with a stated tolerance, so "ring state" has an operational definition.

---

## 5. Task 3 — Nonlinear bump-loss prediction (the failed H3)

### 5.1 What H3 tested [CODE, DOCS]

At s = 0.05, does the maximum-over-ring-states spectral radius of the perturbed Jacobian predict the start-level indicator "EPG norm ratio left [½, 2] within 200 steps"? Criterion AUC ≥ 0.70. Result: **AUC 0.675 (0.550 – 0.809)**, 18 networks, 6,630 starts, 1,417 lost. By criterion this is a failure. By *evidence*, it is inconclusive: the CI contains 0.70.

### 5.2 Diagnostics [RUN]

| Check | Result | Meaning |
|---|---|---|
| Independent re-simulation of all 6,912 s = 0.05 trajectories | **Labels agree 6,912/6,912** (loss and control) | Confirmatory labels are reproducible |
| Oracle perturbation-level score (true loss fraction) | AUC **0.987** | A single scalar per perturbation *could* reach ~0.99; start-level resolution is **not** the ceiling. (I expected otherwise and checked.) |
| Perturbation composition | 16 all-lost, 67 none-lost, 25 mixed (of 108) | Mixed outcomes are rare; the problem is perturbation-level ranking |
| Pooled AUC vs within-network AUC | 0.675 pooled; **median 0.84 within network** | ρ_max ranks well *within* a source network; pooling across networks with different baselines destroys it |
| Unperturbed ρ₀ across networks | 1.00005 – 1.0343 | Large between-network offsets; absolute thresholds are meaningless |
| Fraction lost, ρ_max > 1 vs ≤ 1 | 0.30 vs 0.064 | Weak monotone signal, as expected for a horizon-limited growth |

### 5.3 Candidate predictors, same 6,630 starts [EXPLORATORY — post hoc, same data]

| Predictor | Pooled AUC | Per held-out fly (banc / fafb / hemibrain / mcns) | Median within-network |
|---|---|---|---|
| ρ_max (preregistered) | 0.675 | 0.82 / 0.72 / 0.63 / 0.58 | 0.84 |
| Δρ = ρ_max − ρ₀ (network baseline) | 0.782 (cluster CI 0.65–0.90) | 0.56 / 0.87 / 0.79 / 0.67 | 0.84 |
| ρ_θ (start-resolved, own mask) | 0.788 (0.67–0.89) | 0.62 / 0.89 / 0.77 / 0.67 | 0.88 |
| **Δρ_θ = ρ_θ − ρ₀,θ** | **0.808 (0.70–0.92)** | 0.62 / 0.89 / 0.87 / 0.70 | **0.90** |
| First-order linear amplitude response, max over 200 steps | 0.547 (0.38–0.70) | 0.67 / 0.29 / 0.77 / 0.82 | 0.76 |
| ‖sΔW‖₂ (size baseline) | 0.572 | — | — |
| 20-step amplitude deviation (re-simulated) | 0.57–0.66 | **0.77 / 0.36 / 0.92 / 0.92** (leave-one-fly-out logistic) | — |
| 20-step mask-flip count | 0.47 univariate; **0.29** leave-one-fly-out | — | — |
| 20-step features + Δρ (logistic, LOFO) | 0.695 | 0.88 / 0.56 / 0.51 / 0.87 | — |

Interpretation, kept deliberately modest:

* The H3 shortfall is **mostly a between-network calibration problem**, plus discarding start information by taking a max. (Per-fly AUCs use each fly's own starts; they do not remove between-network offsets inside a fly.)
* **No predictor is robust across all four flies.** `banc` ranks ρ_max best (0.82) and Δρ worst (0.56); `fafb` is the reverse. Early (20-step) features rank mcns and hemibrain at 0.92 but fafb at 0.36. A plausible but untested explanation is **two failure mechanisms** — slow linear growth (visible only to a growth-rate statistic) and fast nonlinear excursion (visible early) — whose mixture differs by fly.
* The 20-step "mask-flip count" is uninformative pooled (0.47) and *anti*-predictive when fitted on three flies and scored on the fourth (0.29), which means its association with loss has a different sign in different flies. This gives **no support** for the naive hypothesis "more switching ⇒ more loss". I do not have a mechanism for the sign change and do not offer one.
* The first-order amplitude response fails, consistent with §3.5: at s = 0.05 the operator-norm ratio exceeds 1 for 71% of units, so linear amplitude prediction is out of regime.

**These are exploratory re-analyses of the data that decided the H3 outcome.** They generate hypotheses (§10), and nothing more.

---

## 6. Task 4 — Dependence-aware statistical inference

### 6.1 Effective sample size

Units: 4 animals; ≤ 3 clean networks per version; 7 versions; 6 targets per network → 108 network × target units. These are strongly nested (target shared, source shared, fly shared). With 27 units per fly the design effect is $1+(m-1)\,\mathrm{ICC}$:

| ICC | n_eff per fly | n_eff total (4 flies) |
|---|---|---|
| 0.3 | 3.1 | 12.3 |
| 0.6 | 1.6 | 6.5 |
| 0.9 | 1.1 | 4.4 |

Any inference that treats 108 units (or 21 pairs) as independent is pseudo-replicated by a factor of ≈ 9–25.

### 6.2 The SAP's confirmatory family cannot reject [RUN — exact enumeration]

`STATISTICAL_ANALYSIS_PLAN.md` runs three directional tests under Holm at α = 0.05:

* SAP-H3 (distance → error), 6 unordered pairs, animal-label permutations: the 4! = 24 relabelings give **24 distinct arrangements** (S₄ acts faithfully on the six edges of K₄), so the minimum one-sided p is **1/24 = 0.0417**.
* SAP-H2 (gain parameterisation), fly-level sign-flips: 2⁴ = 16 assignments, minimum p = **1/16 = 0.0625** (the SAP states this).
* Holm with m = 3 requires the smallest p < 0.05/3 = **0.0167**.

**Neither reaches it, so the family cannot return a confirmatory rejection for any data.** The exact one-sided critical Spearman values for the pair-level test are ρ ≥ 0.900 (n = 5), 0.829 (n = 6), 0.714 (n = 7), 0.643 (n = 8). With 6 pairs one needs near-perfect rank agreement *and* a family without Holm inflation. Options: (i) a single pre-specified primary test at α = 0.05 (minimum attainable 0.0417 is then usable); (ii) a hierarchical model with fly random effects and a posterior statement rather than a p-value; (iii) openly designate the family descriptive. Whichever you choose, state it before the next confirmatory run.

**Naming collision.** The SAP uses "H2" and "H3" for *different* hypotheses (gain parameterisation; distance → error) from preregistration v2's "H2" (post-refit drift) and "H3" (bump loss). Readers and reviewers will conflate them. Rename (e.g. SAP-G2/G3 vs DRIFT-H1/H2/H3).

### 6.3 Preregistered H2 inference [CODE: `confirm_h2.py`]

The primary null permutes scores across **21 unordered version-pairs** treated as exchangeable ("pair-blocks"; 5.1×10¹⁹ assignments, p = 0.144). Pairs that share a fly are not exchangeable, and the SAP itself calls this a "conditional sensitivity". The shared-endpoint alternative (`--permutation version-labels`) exists in the script, but it permutes **7 version labels**, whereas the exchangeable units are the **4 animals** with versions nested inside. Use animal-level relabeling with versions of one fly kept together. Also, "predictor beats distance in ≥ 3 of 4 held-out flies" has null probability 5/16 = 0.31 under coin-flip skill, so it is weak as a stand-alone criterion; fine as a conjunct.

### 6.4 H1 inference and specificity [RUN]

| Quantity | Value |
|---|---|
| Matched median r (prediction and observation from the same ΔW), 104 units | 0.842 |
| Cluster bootstrap over source networks, 95% CI | **[0.800, 0.901]** |
| **Mismatched** median r (prediction from target A vs observation from target B, same source network), 504 pairs | **0.617** |
| Share of mismatched pairs with r ≥ 0.80 | **34%** (matched: 61%) |
| Per-fly matched medians | banc 0.92, fafb 0.83, mcns 0.82, hemibrain 0.78 |

Two consequences. (1) A large share of the correlation comes from a **source-network-specific response shape** shared across perturbations (e.g. an intrinsic heterogeneity field), not from the particular ΔW. The criterion r ≥ 0.80 does not test *perturbation specificity*; a mismatched-target null does. (2) The point estimate meets 0.80 but its cluster CI touches 0.80, and the hemibrain fold (2 networks) is far too small to support the per-fly pass/fail language ("3 of 4 flies"). Report per-fly intervals, not binary verdicts.

### 6.5 H3 inference

The 95% CI "clusters on source networks", but networks of the same fly are not independent either (and 3 `banc` networks give a CI of 0.26–0.98). With four clusters, bootstrap over flies is degenerate. A leave-one-fly-out description, as I used above, is the honest summary. Also, the pooled AUC mixes between- and within-network variation; report **both** (the 0.84 within-network median is the biologically interpretable one; pooled AUC mostly measures calibration across networks).

### 6.6 Recommended structure for the next confirmatory analysis [PROPOSAL]

* **Hierarchical Bayesian model** with fly random effects: $\text{logit}\,P(\text{lost}_{ij})=\beta_0+\beta\,x_{ij}+a_{\text{fly}}+b_{\text{network}}$; report the posterior of β and the leave-one-fly-out predictive log-score. With 4 flies, posterior predictive checks are more honest than p-values.
* Per-fly effect sizes with exact (not asymptotic) intervals; equivalence margins pre-stated (±15° is already in the SAP).
* One primary hypothesis, α = 0.05; everything else labelled secondary/descriptive.

---

## 7. Task 5 — Bayesian expected information gain

### 7.1 Status

Not present in code or docs. The following is what I would implement and what I verified numerically.

### 7.2 Definition and estimators [DERIVED]

For design $d$, parameters $\theta$ and data $y$:

$$\mathrm{EIG}(d)=\mathbb E_{p(\theta)p(y|\theta,d)}\!\left[\log\frac{p(y|\theta,d)}{p(y|d)}\right]=I(\theta;y\mid d).$$

* **Nested Monte Carlo:** $\widehat{\mathrm{EIG}}=\frac1N\sum_n\big[\log p(y_n|\theta_n)-\log\tfrac1M\sum_m p(y_n|\theta_{n,m})\big]$, biased **upward** at small M (bias O(1/M)).
* **Gaussian-linear closed form:** $\theta\sim N(0,\tau^2)$, $y|\theta\sim N(\theta,\sigma^2/n_{\rm eff})$ gives $\mathrm{EIG}=\tfrac12\ln(1+n_{\rm eff}\tau^2/\sigma^2)$.
* **Hierarchical (F flies, n networks per fly, fly SD τ_f, network SD σ, prior SD on the population mean s₀):** $\mathrm{EIG}(\mu)=\tfrac12\ln\!\big(1+s_0^2/(\tau_f^2/F+\sigma^2/(Fn))\big)$, with ceiling $\tfrac12\ln(1+Fs_0^2/\tau_f^2)$ as n → ∞.

### 7.3 Verification [RUN]

Closed form vs nested MC (N = M = 2000, τ = 0.5, σ = 1): n_eff = 4: 0.347 vs 0.341 nats; 21: 0.916 vs 0.919; 108: 1.666 vs 1.666. Bias at n_eff = 21: M = 10 → **1.071** (+17%), M = 50 → 0.955, M = 200 → 0.923, M = 2000 → 0.927 vs true 0.916. Use M ≳ 200.

### 7.4 What it says about *this* project (illustrative; τ_f = 0.3, σ = 1, s₀ = 0.5 are **assumed**)

| Design (4 flies) | EIG about the population-level skill (nats) |
|---|---|
| 1 network per fly | 0.33 |
| 3 networks per fly (current) | 0.61 |
| 9 per fly | 0.89 |
| 27 per fly | 1.09 |
| ∞ per fly (ceiling) | **1.25** |
| Pseudo-replicated, 108 units as independent | **1.67** |

The informative message is structural: **with 4 flies, adding networks saturates at ≈1.25 nats because between-fly heterogeneity, not network noise, is the bottleneck**; treating units as independent overstates information by a factor of ≈ 4.8 (1.67 vs 0.35 for n_eff = 4). More *seeds* is therefore a poor use of compute compared with more *independent connectomes or same-fly variants* (the audit's own weakness #2).

### 7.5 Pitfalls

EIG is prior-dependent (report sensitivity to s₀, τ_f); it is about a *model*, so a mis-specified likelihood (ignoring ICC) is the dominant error here; it is not statistical power, and a large EIG does not mean a threshold will be met; for discrete designs (which experiment next), compare EIG per GPU-hour, not EIG alone.

### 7.6 Where to use it [PROPOSAL]

(i) Choosing between B-pilot-2 (integration), fresh training seeds, and extra same-fly variants; (ii) deciding how many fresh networks the new preregistration needs for a pre-stated posterior width; (iii) reporting H1 as a posterior for the mean fly-level r rather than a pass/fail.

---

## 8. Task 6 — Leakage, reproducibility, claim boundaries

### 8.1 Leakage audit

| Item | Finding | Risk |
|---|---|---|
| Refit train / validation / test headings | Distinct seeds: train 12345, validation 4242, test-40 1001, test-200 1003 [CODE: `fixC_refit_protocols.py`, `refit_save_gains.py`] | **Low.** No heading overlap; restart selection uses validation only. |
| Test seed 1001 also used in `sim_np.hold_error` and in the own-wiring screening of Stage 4d | Selection of source networks (seed pruning; own-error ≤ 80°) used a held-out heading set that is later a test set | **Low–moderate.** Selection on a test set that later reports test error. Immaterial for the drift tests but should be disclosed. |
| Frozen-method hyper-parameters (cutoff 0.97, 5-step window, ±{½, 2} loss band) | Chosen in checks 1b/1c on the **same 18 networks** later used for confirmation (the H3 reconciliation file says "the two archives use the same 18 screened level-zero source networks") | **Moderate.** Confirmation tests *new perturbation directions on old networks*, not new networks. The preregistration discloses this; the paper must not call H1 "out-of-sample" without that qualifier. |
| H3 label uses amplitude relative to the *same ring state's* amplitude; predictor uses the same ring states | Same data pipeline for predictor and outcome (no label leakage; ρ is computed from weights and masks only) | Low |
| Exclusion of starts where the control loses the bump (282 of 6,912 at every s) | Exclusion depends only on the unperturbed network, so it is outcome-independent | Low; but it excludes 20.3% / 12.5% / 40.6% of starts of three networks, which should be reported per network |
| 3 of 21 level-zero networks fail the screen at exactly 90.000° (chance) | The "ring" screen (error ≤ 80° at 40 steps) is lax; **all 18** retained networks have ρ₀ > 1 at some ring state (max over masks 1.00005 – 1.034) [RUN] | **Moderate** for generality: "trained rings" ≠ "continuous attractors" (§2.2b) |
| Post hoc analyses in §5.3 | Exploratory re-use of H3 data | Must not be reported as confirmatory |

### 8.2 Reproducibility audit

| Item | Finding |
|---|---|
| Re-simulation of confirmatory labels | **Exact (6,912/6,912)** [RUN] |
| Floating-point sensitivity | float32 vs float64: ≤ 0.004° max heading difference over 200 steps; relative 10⁻⁷ state noise: ≤ 0.001°; loss flags unchanged [RUN]. The unstable-looking networks (ρ₀ up to 1.034) are numerically *deterministic* over 200 steps. |
| Dependencies | `requirements.txt` lists `neuprint-python, brian2, numpy, scipy, pandas, python-chess` — **unpinned, and missing torch (used by Fix C / refit), scikit-learn, matplotlib**; `python-chess` and `brian2` look legacy |
| Hard-coded paths | `sim_np.py` loads `/home/claude/s4/stage4_params.npz` and `/home/claude/conn/networks` |
| Python-version coupling | `fixB_dependence_aware_stats.py` uses `itertools.batched` (Python ≥ 3.12); not stated |
| Typed constants | Fix B's wiring-distance table `DIST` is hard-coded in the script, not computed from data, so it can silently diverge from `difference_decomposition.csv` |
| Unpacking step | Scripts expect `networks/<version>/...` extracted from the zip; the H1/H3 code can read the zip for the maps only |
| Regression tests for paper numbers | None (the audit notes this) |
| Deposit hygiene | Zenodo file labelled DRAFT; scripts hash absent [DOCS] |
| Naming | SAP/preregistration H-label collision (§6.2) |

**Minimum regression suite** (cheap, high value): Jacobian-vs-FD (§4.3); label reproduction on a 2-network fixture (I already have it: `t9_resim.py`); the 24-arrangement permutation count; exact critical-ρ table; AUC implementation vs `sklearn.metrics.roc_auc_score`; pinned lockfile.

### 8.3 Claim-boundary table

| Claim in docs | Evidence | Verdict | Wording I would allow |
|---|---|---|---|
| "The drift theory predicts drift on real reconstruction differences (H1 passed)" | r = 0.84, slope 0.89 at s = 0.02; CI [0.80, 0.90]; mismatched-target r = 0.62; hemibrain 0.78 | **Qualified** | "A frozen first-order slow-subspace model predicts the *direction-and-magnitude pattern* of 200-step drift for 2% of real reconstruction differences on networks used to develop it; r = 0.84 (95% CI 0.80–0.90), versus 0.62 for a mismatched-perturbation control." |
| "Theory holds wherever the bump survives" (to s = 1, r = 0.77) | Exploratory diagnosis | **Not yet a claim** | Exploratory; flag survivor bias (conditioning on bump survival changes the population as s grows) |
| "H3 failed" | AUC 0.675, CI contains 0.70 | **True by criterion, inconclusive in substance** | "The preregistered criterion was not met; the data do not distinguish AUC 0.675 from 0.70." |
| "H2 failed, theory's scope limit" | ρ 0.125, pair-block p 0.144 | **Premature** | "H2 was not met. The predictor and outcome estimands differ (§9.1), so this does not yet locate a scope limit of the theory." |
| "±1% breaks the network" reframed as two modes | Mechanism test [DOCS] | Supported | Fine as reframed; add the PWA / non-generic-ring explanation (§2.2b) |
| "Bump loss … wiring alone does not predict (open problem)" | Best baseline ρ = 0.30 | **Overstated** | "None of the three wiring-level baselines nor the linear drift predictor ranked post-refit failure; baseline-referenced growth statistics (exploratory) rank bump loss better; the question remains open." |
| "First D estimate from raw imaging data" | D = 0.048 [0.025, 0.087] [DOCS] | Outside this review's evidence | Needs τ/Δt mapping before comparison with model drift (§2.2c) |
| "Pipeline ≈ fly withdrawn" | 90% CI −43.6° to +29.2° | Correct | — |

---

## 9. Why H2 and H3 failed — a mathematical diagnosis

### 9.1 H2 (predict post-refit 200-step error)

Five separable problems [CODE + DERIVED unless marked]:

1. **Estimand mismatch.** Predictor: mean over 64 start headings of |200-step *endpoint* drift of the **source ring** under ΔW_post|. Outcome `test200`: *time-averaged* |heading error vs the cue| over steps 5–199 of the **refit network simulated from the cue** (`heading_error` averages |d| over t ≥ CUE). These coincide only if (a) the refit network's ring equals the source ring and (b) drift is linear in time. Neither is guaranteed after refitting 30–400 gains for 40-step error.
2. **Censoring.** A lost bump yields error near chance (the three non-trained networks read exactly 90.000°). With ≈ 49% of refit starts losing the bump [DOCS], `test200` is a *mixture* of a drift-driven continuous part and a ΔW-insensitive plateau. Spearman ρ against a mixture is dominated by which component each unit belongs to.
3. **Linear regime violated (likely).** For full-scale source→target differences (s = 1) the median α‖ΔW‖₂/gap is ≈ 50 (§3.5). I did not compute the post-refit ΔW (refit gains were not re-applied here); because the refit only rescales rows, I expect the same order of magnitude, but that is an expectation, not a measurement. If confirmed, failure of a first-order predictor is *expected* rather than a scope discovery.
4. **Effective n.** 108 units from 4 flies (n_eff ≈ 4–12). The pooled ρ criterion of 0.50 with a pair-block exact test is not a calibrated test (§6.3).
5. **Self-consistency.** The "self-consistent drift" analysis returned ρ = −0.28 [DOCS]. A negative association with a drift predictor that works for bump-intact starts (§5) points toward censoring (item 2) rather than a failed theory — consistent but **untested**.

### 9.2 H3 (predict bump loss)

1. **Max over starts** collapses 64 distinct local Jacobians to one number.
2. **Absolute ρ across networks** with ρ₀ spanning 1.00005–1.034.
3. **ρ vs horizon-limited growth** ($\rho^{2T}$ vs 2) and **non-normal transient amplification of the same size as the threshold** (§3.7).
4. **Mask-dependence:** the Jacobian at the base mask ignores units within perturbation-scale of their kinks; ρ is discontinuous in the mask.
5. **Criterion at the point estimate** with an interval ±0.13 wide (18 networks).

---

## 10. Competing methods

Notation: $\theta$ = ring heading index; $J_\theta$, $J'_\theta$ = masked micro-step Jacobians of the source and perturbed network at ring state $h^*(\theta)$; $T$ = 200 steps (400 micro-steps); $n$ = 434 neurons; $M$ = number of distinct masks (≤ 64); $K$ = number of near-kink units.

All proposals share the same **validation protocol** (§10.6) and must be preregistered **on fresh networks**.

### 10.1 M1 — Finite-time, baseline-referenced, start-resolved growth index (for H3)

**Derivation.** Let the dominant instability of the perturbed linearisation at ring state θ be $\rho'_\theta=\rho(J'_\theta)$ and that of the unperturbed network $\rho_\theta=\rho(J_\theta)$. If an unstable mode is excited at relative amplitude η₀ and grows at rate $\ln\rho'_\theta$ per micro-step, the amplitude ratio leaves $[1/2,2]$ within $2T$ micro-steps when $\eta_0\,(\rho'_\theta)^{2T}\ge2$. Because the *control* network already tolerates $\rho_\theta>1$ (71% of states), the identifiable quantity is the excess growth

$$z_\theta=2T\,[\ln\rho'_\theta-\ln\rho_\theta],\qquad \Pr(\text{lost}\mid\theta)=\sigma(\beta_0+\beta z_\theta+b_{\rm net}).$$

For non-normal $J'$, replace $\rho'$ by the finite-horizon gain $\Gamma_T(\theta)=\tfrac{1}{2T}\ln\max_{k\le T}\|J'^{\,k}_\theta\|_2$, and report both.

**Assumptions.** Loss is driven by growth along a *stable-enough-to-linearise* eigen-direction; the mask at $h^*(\theta)$ is representative of the trajectory over T; η₀ is roughly constant across starts (absorbed in $\beta_0$ and a random intercept).

**Complexity.** Eigenvalues: $O(Mn^3)\approx 64\times8\!\times\!10^7\approx5\times10^9$ flops per perturbation (dense), or $O(Mkn^2)$ with ARPACK for the top eigenvalue; Γ_T adds $O(\log T)$ SVDs of $n\times n$ matrices by repeated squaring. 108 perturbations took ≈ 6 min for ρ_θ in my run [RUN].

**Baselines.** ρ_max (AUC 0.675), Δρ (0.782), ‖sΔW‖₂ (0.572), 20-step early-simulation features (LOFO 0.57–0.70).

**Falsifiable criteria (pre-state).** On fresh networks, leave-one-fly-out: (a) **pooled AUC ≥ 0.75 and paired cluster-bootstrap difference vs ρ_max ≥ 0.08 with CI excluding 0**; (b) **AUC ≥ 0.60 in every held-out fly**; (c) calibration slope β within [0.7, 1.3] on the log-odds of $z_\theta$ after per-network centering. **Failure of (b)** — e.g. the `banc` drop to 0.56–0.62 seen here — means the method is not general across reconstructions and the two-mechanism hypothesis (M3/M4) takes over.

*Prior support:* Δρ_θ AUC 0.808 (0.70–0.92) [EXPLORATORY].

### 10.2 M2 — Switched-system (piecewise-affine) stability with kink-margin awareness (for H3)

**Derivation.** Near the ring state, the active set can flip for units with $|h_i|<m_\theta$, where $m_\theta\approx\|\delta h\|_\infty$ is the displacement induced by the perturbation. Let $K_\theta$ be those units and $\mathcal D_\theta$ the set of masks differing from $D_\theta$ only on $K_\theta$. The perturbed dynamics near the ring is a switched linear system with matrices $\{J'_D:D\in\mathcal D_\theta\}$; its worst-case growth is the **joint spectral radius**

$$\hat\rho_\theta=\lim_{k\to\infty}\max_{D_1\ldots D_k\in\mathcal D_\theta}\|J'_{D_k}\!\cdots J'_{D_1}\|^{1/k}\ \ge\ \max_{D\in\mathcal D_\theta}\rho(J'_D).$$

A computable *upper* bound is a common quadratic Lyapunov function: find $P\succ0$ with $J'_D P J'^{\,\top}_D\preceq\gamma^2P$ for all $D\in\mathcal D_\theta$. The kink-aware lower bound $\rho_m=\max_{S\subseteq K}\rho(J'_S)$ can be estimated without $2^{|K|}$ eigendecompositions by first-order eigenvalue sensitivity: flipping unit i adds the rank-one term $\pm\alpha\,e_i^\top W'_i$, giving $\delta\lambda_k=\pm\alpha\,(\ell_k)_i\,(W'_i r_k)/(\ell_k^H r_k)$, so $\rho_m\approx\rho_0+\sum_i\max(0,\delta\lambda_i)$ costs one eigendecomposition plus $O(n|K|)$.

**Assumptions.** Instability, not saturation, drives loss (ReLU is unbounded so growth is not clipped); the margin m is small enough that first-order sensitivity is valid; $K$ is small (median 1 unit below 10⁻³·max, ≈ 9 below 10⁻² [RUN]).

**Complexity.** Sensitivity version: $O(Mn^3+Mn|K|)$. Exact exhaustive version: $O(2^{|K|}n^3)$ — only for $|K|\le8$. SDP certificates: infeasible at n = 434; use a k ≈ 20 dimensional subspace (heuristic only, no guarantee).

**Baselines.** M1's Δρ_θ (the margin-aware radius must beat it); ρ_θ at the base mask.

**Falsifiable criteria.** (a) ρ_m improves AUC over ρ_θ (same fresh set) by ≥ 0.04 pooled, CI of paired difference excluding 0; (b) **mask-sensitivity check:** the AUC difference ρ_m − ρ_θ must be larger in the stratum of starts with |K| ≥ 5 than in the stratum with |K| ≤ 1 (otherwise the *mechanism* — kink sensitivity — is not what is helping); (c) the sensitivity formula must agree with exhaustive eigen-recomputation to 10⁻⁴ on ≥ 95% of tested states. Failure of (b) falsifies the kink-margin explanation even if (a) passes.

### 10.3 M3 — Attractor basin geometry: escape radius along perturbation-induced displacement (for H3 and H2)

**Derivation.** Let $\mathcal B_T(\theta)=\{\delta h:\ \text{the trajectory from }h^*(\theta)+\delta h\text{ keeps the amplitude ratio in }[1/2,2]\text{ for }T\text{ steps under the **unperturbed** dynamics}\}$. The **escape radius** along unit direction e is $r_B(\theta,e)=\inf\{c>0:\ h^*+ce\notin\mathcal B_T\}$. A weight perturbation acts as a persistent forcing $f_\theta=\varphi(h^*)\Delta W$ whose finite-time displacement is $\delta_T=\alpha f_\theta(I+J_\theta)\sum_{k<T}J_\theta^{2k}$ (exact for the linear part; Σ truncated at T). The predictor is the normalised displacement

$$Q(\theta)=\frac{\|\delta_T(\theta)\|}{r_B(\theta,\delta_T/\|\delta_T\|)},\qquad \text{lost}\iff Q\gtrsim1.$$

Key property: **r_B is a property of the source network and is computed once**, then re-used for every ΔW, so the per-target cost is a linear response plus a table lookup. Anisotropy of $r_B$ (ratio of smallest to median radius over directions) is itself a geometry statistic: it says *which* perturbation directions the network is fragile to — the biologically interesting output.

**Assumptions.** Loss is escape from a basin of the unperturbed ring (not a bifurcation of the perturbed system); the displacement direction is well approximated by the first-order response; r_B in a k-dimensional dominant-direction subspace (k ≈ 8–16, e.g. the top left-singular vectors of $\sum_kJ^{2k}$) captures the relevant geometry.

**Complexity.** Per source network: $64\theta\times k\ \text{directions}\times8$ bisections $\times$ one 400-micro-step simulation ($\approx400\cdot2n^2\approx3\!\times\!10^8$ flops) ≈ 1.5×10¹¹ flops for k = 8 — minutes on 2 cores — amortised across all targets.

**Baselines.** $\|\delta_T\|$ alone (no geometry; this isolates the value of r_B); Δρ_θ; early-simulation features.

**Falsifiable criteria.** (a) AUC(Q) ≥ AUC(Δρ_θ) + 0.05 pooled and in ≥ 3/4 held-out flies; (b) the *geometry* contributes: AUC(Q) − AUC(‖δ_T‖ alone) ≥ 0.05 (otherwise r_B is irrelevant and the approach reduces to a size statistic); (c) calibration: log-odds slope on log Q in [0.7, 1.3], and P(lost) crosses 0.5 for Q ∈ [0.5, 2]. **Failure of (b)** falsifies the geometric account.

**Caution from data.** The first-order amplitude response fails at s = 0.05 (AUC 0.547), so M3 must be validated at **s ≤ 0.02** first; at larger s the linear δ_T is out of regime and Q must use a nonlinearly computed displacement (one forward simulation to T/10, extrapolated).

### 10.4 M4 — Hurdle empirical-risk model for post-refit error (replaces H2's estimand)

**Derivation.** Let $L\in\{0,1\}$ be bump loss and $C$ the chance-level error (90° for uniform headings under a constant decode; the three failed-to-train networks read exactly 90.000°). Then

$$\mathbb E[\text{test200}\mid x]=\hat p(x)\,C+\big(1-\hat p(x)\big)\,\hat D(x),$$

with $\hat p$ from M1 or M3 (logistic in $z_\theta$ or $\log Q$) **evaluated on the refit network's own ring** (settle it from cues; compute its Jacobian and growth index there, not relative to the source ring), and $\hat D$ from the drift model of §10.5 *also on the refit network's own ring and with time-averaging matched to the outcome*: $\hat D=\frac1{T}\sum_t|\theta_t^{\rm pred}-\text{cue}|$ rather than the endpoint.

**Assumptions.** Loss and drift are conditionally separable; C is constant; the refit network has a recoverable ring (otherwise p̂ → 1 and the predictor degrades gracefully).

**Complexity.** One settle + one eigen-sweep per refit network: $O(Mn^3)$ plus the amortised M3 table (needs one table per *refit* network — costlier than per-source; use only M1 for p̂ if budget-limited).

**Baselines (pre-specified).** Wiring distance (ρ = 0.075), ‖ΔW_post‖_F (0.086), the preregistered source-ring predictor (0.125), constant-chance predictor, and p̂ alone.

**Falsifiable criteria.** On fresh refits (same protocol), leave-one-fly-out: (a) **pooled Spearman ρ ≥ 0.35** (I recommend lowering the earlier 0.50 given n_eff ≈ 4–12; document why) **and** ≥ 0.15 above the best baseline in ≥ 3/4 held-out flies; (b) calibration of predicted lost-fraction vs observed, slope in [0.7, 1.3]; (c) a **proper scoring rule** (log-score for L, CRPS for test200) better than the constant predictor in every fly. If (a) fails with p̂ and D̂ both well-calibrated, H2 can be settled as "not predictable from the weights in this model class", a stronger and cleaner negative than the current one.

### 10.5 M5 — Mode-resolved, leak-aware finite-time drift with pinning (strengthens H1; supplies D̂ for M4)

**Derivation.** On the slow subspace (2D here) write $a_{n+1}=\Lambda a_n+c(\theta)$, $\Lambda=\mathrm{diag}(\lambda_1^2,\lambda_2^2)$ (per step), $c=\alpha\,p\,(I+J)r_i$ per mode. Then

$$a_n=\sum_{k<n}\Lambda^k c=\mathrm{diag}\big(S_n(\lambda_i^2)\big)\,c,\qquad \Delta\theta_n=\sum_i S_n(\lambda_i^2)\,(\ell_i\!\cdot g)\,c_i,$$

with $S_n$ as in §3.4. Three regimes follow: $|\lambda_i|<1$ gives **pinning** with bounded displacement $c_i/(1-\lambda_i^2)$ (a stable heading exists where the effective speed field has a zero crossing with negative slope); $|\lambda_i|=1$ gives linear drift; $|\lambda_i|>1$ gives exponential growth (which M1 must flag as bump loss rather than drift). Following the bump around the ring (as the frozen method does) then applies to the *leaky* speed field.

**Assumptions.** Two-mode reduction (verified: 2 modes at all masks in 18 networks); constant forcing during the horizon; base state quasi-static (error floor in §4.2).

**Complexity.** Identical to the frozen method; the only change is replacing a 5-step average by $S_n(\lambda_i^2)$.

**Baselines.** The frozen constant-speed follow-the-bump (r = 0.84, slope 0.89 at s = 0.02); full linear response (r 0.98 at 20 steps [DOCS]).

**Falsifiable criteria.** On the H1 data, restricted to networks with ρ₀ ≥ 1.003 (where §3.4 predicts the largest bias; 11 of the 18 networks, by max-over-masks ρ₀): the median |slope − 1| must fall by ≥ 0.10, and the mismatched-target r must **not** rise above the matched r (specificity preserved). On the remaining networks, r must not decrease by more than 0.02. If both fail, finite-time leakage is immaterial and the frozen constant-speed approximation stands.

### 10.6 Common validation protocol (applies to M1–M5)

* **Fresh data.** Train *new* clean seeds (e.g. seeds 3–5 for all 7 versions; note the preregistration's "no additional seeds" rule applies to the *old* study and a new preregistration is required). Re-use none of the 18 networks for confirmation; keep them as the development set.
* **Leave-one-fly-out**, with the four animals as folds; report per-fly values, not just pooled.
* **Specificity control** for every drift or loss claim: mismatched-target correlation and a shuffled-ΔW null (random ΔW with the same ‖ΔW‖_F and cell-type structure).
* **Calibration** reported with discrimination (slope/intercept, Brier or log-score), not AUC alone.
* **Pre-stated decision rules** as in 10.1–10.5; thresholds are tied to the observed CI widths here (≈ ±0.13 for 18 networks).
* **Estimand discipline:** write each outcome as a formula (endpoint vs time-average, bump-intact vs all) and require the predictor to compute exactly that quantity.

### 10.7 Comparison

| Method | Targets | New math | Cost vs current | Strongest prior evidence | Main risk |
|---|---|---|---|---|---|
| M1 | H3 | Baseline-referenced, start-resolved growth; Γ_T for non-normality | ≈ same (6 min / 108 perturbations) | Δρ_θ AUC 0.81 (exploratory) | `banc` generalisation (0.62) |
| M2 | H3 | Switched-system radius, kink sensitivity | +O(n\|K\|) | None (new) | May add nothing beyond M1 |
| M3 | H3, H2 | Escape radius / anisotropy | +10¹¹ flops per source network, amortised | None (new); linear amplitude response failed (0.547) | Needs a nonlinear displacement at larger s |
| M4 | H2 | Hurdle estimand | +refit-ring settle | Consistent with censoring (untested) | Still needs M1/M3 for p̂ |
| M5 | H1, H2 | Exact finite-time sum, pinning | none | Derivation only | Possibly immaterial |

**Recommended order:** M1 and M5 first (cheapest, most likely to help), then M4 (fixes H2's estimand regardless), then M3 and M2 only if M1 fails criterion (b).

---

## 11. Assumptions challenged

| # | Assumption in the current work | Status | Basis |
|---|---|---|---|
| A1 | Bump loss is a property of the connectome difference | **False** — it is a property of (source network, difference, start) | Within-network AUC 0.84 vs pooled 0.675 |
| A2 | ρ > 1 means instability | **Not at horizon 200** | 71% of control-intact starts have ρ₀,θ > 1; perturbed loss 23% vs 17% for ρ₀,θ ≤ 1 |
| A3 | Slow-subspace projection is ill-conditioned | **Not supported** | ‖P‖₂ ≈ 1.9; failure was rank 1 vs 2 |
| A4 | s = 0.02 is a small perturbation | **Not established** | α s ‖ΔW‖₂/gap median 0.99; drift RMS 91° |
| A5 | r ≥ 0.80 shows the theory predicts *this* ΔW | **Partly** | Mismatched r = 0.62; 34% ≥ 0.80 |
| A6 | Clean networks are continuous rings | **Approximately** | |λ₁−1| ≈ 5×10⁻⁴ to 3×10⁻², fp residual 10⁻⁴–10⁻²; exact rings are non-generic in a PWA system |
| A7 | 108 units / 21 pairs are the sample | **False** | n_eff ≈ 4–12 |
| A8 | The SAP can confirm anything | **False** | Min p 0.042 > Holm 0.0167 |
| A9 | Preregistered H2 estimand is what refit minimises | **False** | Endpoint source-ring drift vs time-averaged refit error |
| A10 | The 4 failure thresholds (0.5 / 0.70 / 0.80 / 3-of-4) are decisive | **No** | CI widths ±0.13; 3-of-4 has null probability 0.31 |
| A11 | Numerical noise explains the awkward networks | **Refuted** | float32/64 and 10⁻⁷ noise: ≤ 0.004° |
| A12 | One step has a physical time, so D (rad²/s) is comparable with model drift | **Unstated** | Needs τ, Δt |
| A13 | "Same 18 networks" confirmation is out-of-sample | **Partly** | Hyper-parameters developed on them |
| A14 | H2 failure marks a theory scope limit | **Premature** | Estimand mismatch + censoring |

---

## 12. Recommended sequence

1. **Before anything else:** fix SAP (single primary test or hierarchical model), rename H-labels, add the regression suite (§8.2), pin the environment.
2. **Cheap, no new training:** implement M5 and M1 on the existing 18 networks; report as exploratory development (they are post hoc).
3. **Preregister** M1/M4/M5 (and M3 only if budget allows) with the thresholds in §10; deposit before generating fresh seeds.
4. **Train fresh clean seeds** (≥ 3 per version, new seeds), run LOFO; compute EIG-per-GPU-hour to choose seeds vs same-fly variants.
5. **Rewrite the claims** per §8.3. The honest headline is: *a first-order slow-subspace model predicts drift for a small fraction of a real reconstruction difference with perturbation-specific skill above a mismatched control; bump loss is predicted within a network but not yet across networks or flies.*

---

## Appendix A — Reproduction log

Companion archive `review_scripts_and_outputs.zip` (not part of the repo). Scripts are run with `python3 -I`, re-using the repo's functions unchanged:

| Script | What it does | Key output |
|---|---|---|
| `common.py` | Builds the 18 screened rings from the repo's own functions | — |
| `t1_spectral.py` | Spectra, ‖P‖₂, κ, Henrici, ‖J^{2n}‖ | `t1_spectral.csv` |
| `t2_fd.py`, `t2b_fd_resp.py` | Jacobian FD; first-order response vs ε; kink margins; state-noise stability | `t2_jac.csv`, `t2b.csv` |
| `t3_ceiling.py` | Oracle AUC ceiling; within-network AUC | stdout |
| `t4_h3alt.py`, `t13_rho_theta.py`, `t14_eval_theta.py` | Δρ, ρ_θ, Δρ_θ | `h3_alt_table.csv`, `rho_theta.csv` |
| `t5_linamp.py` | First-order amplitude response | `lin_amp.csv` |
| `t6_numfrag.py` | float32 vs float64, noise | `t6.csv` |
| `t7_h1null.py` | Matched vs mismatched H1 correlation; cluster CI | stdout |
| `t8_stats_eig.py`, `t12_eig_design.py` | Permutation structure, critical ρ, EIG | stdout |
| `t9_resim.py`, `t11_eval.py` | Independent re-simulation (label replication) and early-feature models | `resim.csv` |
| `t10_nh.py` | α s ‖ΔW‖₂ / spectral gap | stdout |

Re-simulation uses the repo's float32 update; it reproduced every loss flag in `confirm_h1_h3.csv` (s = 0.05).

## Appendix B — What would change my conclusions

* If `MATHEMATICAL_VERIFICATION.md` or `SCIENTIFIC_AUDIT.md` define the six tasks differently, relabel §§3–8; the evidence is unaffected.
* If a different "ring" screen (e.g. ρ₀ ≤ 1.001 at all states) were used, T1/T3 statistics would change for 3–5 networks; I used the repo's screen.
* The exploratory predictors in §5.3 are the single most likely thing to look better or worse on fresh networks. Treat the quoted AUCs as development-set values.
