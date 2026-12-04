# Biological Calibration Methods (`P6A-F02`)

## 1. Real Behavioral Dataset Used

- **Source:** Local DANDI 000289 *Drosophila* heading diffusivity tables (`load_dandi_000289_reference_tables("references")["per_fly_D"]`, 11 real flies).
- **Split:** Strictly chronological/index-based 6 train flies (`train_mean_D = 0.0726 rad^2/s`) vs 5 held-out test flies (`test_mean_D = 0.05099 rad^2/s`).

## 2. Calibration Procedure & Honest Negative Result

- Evaluated FAFB `seed=0, noise_level=0.0` compass hold over `steps=40` across candidate additive angular noise amplitudes $\sigma \in \{0.02, 0.05, 0.10, 0.15\}$.
- **Observed Result:**
  - `best_sigma`: `0.15` (lowest train MAE `1.50939 rad^2/s`).
  - `heldout_mae_rad2_s`: `1.531 rad^2/s` vs `zero_noise_baseline_mae_rad2_s`: `0.05099 rad^2/s`.
  - `calibration_improves_heldout`: **`false`**.
- **Scientific Diagnosis:** The deterministic FAFB `seed=0` network exhibits substantial deterministic angular drift over 40 steps ($\approx 1.6\text{ rad}^2$), dominating biological diffusivity ($\approx 0.05\text{ rad}^2/\mathrm{s}$). Tuning post-hoc observation noise $\sigma$ cannot compensate for uncalibrated deterministic ring drift; reducing `est_D` to biological levels requires retraining/regularizing recurrent weights rather than post-hoc noise fitting.

## 3. Blocked Scope

- **Intracellular Patch-Clamp Calibration (`P6A-F02`):** LIF, AdEx, and conductance-based synapse parameters cannot be calibrated against intracellular patch-clamp recordings because no raw NWB patch-clamp dataset is present locally and external downloads are blocked by the host proxy (`127.0.0.1:65413`).
