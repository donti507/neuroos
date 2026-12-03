# NeuroOS Phase 3 Implementation Report: Scientific Intelligence Engine

**Scope:** Execution of Tracks A–D grounded in `research/external_review/NEUROOS_INDEPENDENT_MATHEMATICAL_REVIEW.md`, `NEUROOS_BIOLOGICAL_EVIDENCE.md`, `review_scripts_and_outputs.zip`, and Phase 2 audit reports.  
**Integrity Boundary:** `references/` remains 100% unmodified; previous preregistrations (`PREREGISTRATION_V2.md`, Zenodo `23382486` & `24757568`) were not altered; no frontend was designed.

---

## 1. Mathematical & Scientific Challenges to External Reports

Rather than accepting external recommendations uncritically, we audited and challenged both reports before implementation:

1. **Challenge to Claude's M5 ($S_n(\lambda_i^2)$ vs. `follow_bump` Euler integration):**  
   Claude's §3.4 & §10.5 propose replacing the 5-step average speed by the 200-step geometric sum $\sum_i S_{200}(\lambda_i^2)(p r_i)(\ell_i g)$, while §10.5 also states *"Following the bump around the ring (as the frozen method does) then applies to the leaky speed field."* Feeding a 200-step cumulative sum directly into 200 unit Euler steps would double-count by $200\times$. In `m5_mode_resolved_drift` (`src/neuroos/trust/exploratory_extensions.py`), we explicitly separate `direct_displacement` ($\sum_i S_T(\lambda_i^2)(p r_i)(\ell_i g)$) from `effective_speed = direct_displacement / T` before `follow_bump` integration, recovering exact $\lambda_i \to 1$ consistency.
2. **Challenge to Claude's M1 ($\Gamma_T$ micro-step vs. full-step notation):**  
   Claude's §10.1 wrote $\Gamma_T(\theta) = \frac{1}{2T}\ln\max_{k\le T}\|J'^k_\theta\|_2$ (mixing $k \le T$ micro-step powers with $2T$ normalization), whereas `t1_spectral.py` computed full-step powers $\|J^{2n}\|_2$. Our implementation uses exact full-step powers $\|J'^{2k}_\theta\|_2$ normalized by $2T$.
3. **Challenge to Claude's H1/H3 Scope & M1 Universality:**  
   We reproduced Claude's exact archive AUCs on `review_scripts_and_outputs.zip` (`n = 6,630`, `lost = 1,417`): `rho_max` **0.6749**, `rho_theta` **0.7880**, `dtheta` ($\Delta\rho_\theta$) **0.8083**. However, per-fly `dtheta` drops on `banc` (`0.62`), confirming M1 is `EXPLORATORY` and not yet a universal cross-fly predictor.
4. **Challenge to Biomni's Bibliography & Cross-Phylum Homology:**  
   Biomni's primary citations that appear in `references/2610.29205v2.pdf` and `HANDOFF_v3.pdf` (Seelig & Jayaraman 2015, Kim et al. 2017, Turner-Evans et al. 2017, Hulse et al. 2021, Schlegel et al. 2024, Dorkenwald et al. 2024, Basnak et al. 2025 / DANDI 000289, Scheffer 2025, Biswas et al. 2024, Berg et al. 2026, Bates et al. 2026) are verified. Unverified external citations (e.g., Ajabi et al. 2023 rodent thalamus, Currier & Clandinin 2025, Rozenfeld et al. 2023, An 2026, Plitt et al. 2025, Schwartzman et al. 2026) are treated strictly as `[HYPOTHESIS]`/`[PREDICTION]` context rather than established fly compass physiology.

---

## 2. Implemented Capabilities Across Tracks A–D

| Track | Module(s) | Implemented Components | Epistemic Tag |
|---|---|---|---|
| **Track A** | `neuroos.trust.exploratory_extensions` | `m1_finite_time_growth` ($z_\theta, \Delta\rho_\theta, \Gamma_T$), `m5_mode_resolved_drift` ($S_T(\lambda_i^2)$ + pinned/neutral/unstable regimes), `non_normal_diagnostics` (Henrici, $\max\|J^{2n}\|_2$), `trajectory_dependent_jacobian`, `perturbation_specificity_control`, `reproduce_exploratory_aucs` | `EXPLORATORY` |
| **Track B** | `neuroos.twin.biological`, `neuroos.twin.dandi` | `NeuronIdentityRecord` & `build_cross_connectome_mapping_table`, `decompose_reconstruction_vs_biological_variance`, `simulate_stochastic_and_gain_controlled` (Bernoulli weak-synapse release + slow EPG gain control; preserving `simulate_hold` as reference), `extract_epg_bump_metrics` (phase, PVA amplitude, periodic FWHM, MSD $D$) & `load_dandi_000289_reference_tables` | `EXPLORATORY` / `V3_AUDIT` |
| **Track C** | `neuroos.experiment.design`, `research/preregistration/` | `exact_animal_label_permutation` (catches $n=4$ Holm $m=3$ unrejectability: $p_{\min}=1/24=0.0417 > 0.0167$), `gaussian_linear_eig`, `hierarchical_fly_eig`, `nested_mc_gaussian_eig`, `design_next_experiment`, and `PREREGISTRATION_V3_PHASE3.md` (strictly separating 18 dev networks from fresh seeds $\ge 3$) | `V3_AUDIT` / `EXPLORATORY` |
| **Track D** | `neuroos.api`, `requirements.lock.txt`, `tests/` | `NeuroOSBackend` facade & `SimulationRequest` contract across all 6 modules, pinned `requirements.lock.txt`, and `tests/test_phase3_intelligence.py` | Engineering |

---

## 3. Measured Benchmarks & Verification

### Phase 3 Benchmarks (`fafb`: 433 neurons, 64 headings, CPU)
- `M1(64h, rho_theta)`: **5.6686 s**
- `M1(64h, +Gamma_T)`: **77.5281 s** (repeated full-step matrix powers + SVDs across masks)
- `M5(64h, S_200)`: **7.9914 s**
- `NonNormal(1 mask)`: **2.2942 s**
- `ArchiveAUCs(6630)`: **0.1041 s** (exact reproduction: `rho_max=0.6749`, `rho_theta=0.7880`, `dtheta=0.8083`)
- `NestedMC_EIG(N=2000, M=2000)`: **0.6495 s** (agrees with closed-form Gaussian-linear EIG within `< 0.05` nats)

### Remaining Open Questions & Limitations
1. **Fresh Confirmation Data:** Seeds $\ge 3$ across all 7 versions must be trained under `PREREGISTRATION_V3_PHASE3.md` before any M1/M5/M4 confirmatory claim can be made.
2. **Cross-Fly M1 Generalization (`banc`):** M1 drops to AUC `0.62` on `banc` in the development archive; whether non-normal $\Gamma_T$ or switched-system M2/M3 resolves `banc` remains open.
3. **Unverified Biomni Citations & Raw `.nwb` Files:** Local `.nwb` files for DANDI 000289 are not bundled in `references/` (only extracted CSV tables are present); `NWBPhysiologyAdapter` requires `pynwb` and actual `.nwb` files.
