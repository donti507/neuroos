# Preregistration v3 (Phase 3): Testing M1, M5, and M4 Hurdle Predictors on Fresh Connectome Networks

**Status:** Pre-data specification for NeuroOS Phase 3 confirmatory extension.  
**Boundary:** Does **not** modify `references/chessfly/new_study/PREREGISTRATION_V2.md` (Zenodo `doi:10.5281/zenodo.24757568`) or Preregistration v1 (`doi:10.5281/zenodo.23382486`).

---

## 1. Strict Separation of Development vs. Fresh Confirmation Data
- **Development Set (Frozen, Never Reused for Confirmation):** The 18 converged Stage 4d level-0.0 networks (`seeds 0–2` across 7 versions) used to develop `drift_check1c.py`, `M1`, and `M5` in `research/external_review/`.
- **Fresh Confirmation Set (To Be Generated After Deposit):** Train **new clean seeds (`seeds 3, 4, 5`)** across all 7 wiring versions (`mcns`, `mcns_neuprint`, `hemibrain`, `fafb`, `fafb_unfiltered`, `fafb_buhmann`, `banc`) and generate fresh Fix C cold-start/restart refits on those seeds.

## 2. Corrected Statistical Inference Plan
To resolve the Holm $m=3$ unrejectability bug identified in `NEUROOS_INDEPENDENT_MATHEMATICAL_REVIEW.md` §6.2 ($p_{\min} = 1/24 = 0.0417 > 0.05/3 = 0.0167$):
- **Single Primary Confirmatory Test ($\alpha = 0.05$):** Leave-one-fly-out (4-animal) evaluation of **M1** ($z_\theta = 2T[\ln\rho'_\theta - \ln\rho_{0,\theta}]$) against baseline $\rho_{\max}$ on fresh seeds at $s = 0.05$.
- **Secondary / Descriptive Endpoints (Unadjusted, Reported with Per-Fly Intervals):**
  - **M5** (mode-resolved finite-time geometric sum $S_T(\lambda_i^2)$) vs. frozen 5-step constant-speed extrapolation on fresh networks with $\rho_0 \ge 1.003$.
  - **M4 Hurdle Model** ($\mathbb{E}[\text{test200}] = \hat{p}_{\text{M1}} \cdot 90^\circ + (1 - \hat{p}_{\text{M1}})\hat{D}_{\text{M5}}$) evaluated on the **refit network's own settled ring** with time-averaged error matching `test200`.

## 3. Pre-Stated Falsifiable Decision Criteria & Specificity Controls
1. **M1 (Bump Loss):** Pooled AUC $\ge 0.75$ **and** paired cluster-bootstrap $\Delta\text{AUC}(\text{M1} - \rho_{\max}) \ge 0.08$ (95% CI excluding 0) **and** held-out fly AUC $\ge 0.60$ in all 4 flies. Failure in any fly (e.g., `banc` drop) falsifies universality of M1.
2. **M5 (Finite-Time Drift):** On networks with $\rho_0 \ge 1.003$, median $|\text{slope} - 1|$ improves by $\ge 0.10$ relative to constant-speed extrapolation **without** increasing mismatched-target correlation above matched correlation.
3. **Specificity Controls (Mandatory):** Every drift test must report both **matched-target** $r$ and **mismatched-target** null $r$ (plus norm-matched shuffled $\Delta W$ null).
