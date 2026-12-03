# Independent Claude Mathematical & Scientific Review Tasks

Structured review prompts for independent mathematical and scientific verification by **Claude** across all six NeuroOS modules.

---

## 1. NeuroTwin Review Prompt (Rate Dynamics, Calibration & Refit Optimization)
> Review `src/neuroos/twin/simulator.py` against `references/chessfly/new_study/code/stage4d_final.py` and `fixC_refit_protocols.py`. Check: (a) whether `simulate_hold` reproduces the exact discrete-time 2-microstep update, cue/base input gating, and wrapped error window ($t \ge 5$); (b) whether `amp_ratio` relative to $t = \text{cue\_steps}-1$ introduces any bias compared to `settle_ring` amplitude; and (c) whether `refit_cell_type_gains` properly isolates training, validation, and test headings without data leakage.

## 2. NeuroTrust Review Prompt (Slow-Subspace Drift Theory & Bump-Loss Boundary)
> Review `src/neuroos/trust/slow_subspace.py` and `src/neuroos/trust/distances.py` against `drift_check1c.py`, `confirm_h1_h3.py`, and `fixA_depth_matched_distances.py`. Check: (a) mathematical equivalence of the oblique biorthogonal projector $P = V(U^{\mathrm{H}}V)^{-1}U^{\mathrm{H}}$ and 5-step dual gradient accumulation; (b) conditioning risks when $|\lambda_1| \approx |\lambda_2| \approx 1$ or when noise-trained networks have $|\lambda_1| < 0.97$; and (c) what nonlinear stability or Lyapunov criteria might succeed where H3's perturbed spectral radius ($\text{AUC}=0.675$) failed to predict full-scale bump loss.

## 3. NeuroCausal Review Prompt (Ring Geometry & In-Silico Perturbation Validity)
> Review `src/neuroos/causal/mechanisms.py` against `mechanism.py` and `h4_all.py`. Check: (a) whether `pc2_variance >= 0.70` and `|winding| ~ 1.0` are sufficient proxies when `ripser` is absent, or whether distorted loops (Table S2) can pass those two checks without $H_1$ persistence; and (b) whether `run_silencing_intervention` enforces strict separation between `IN_SILICO_CAUSAL` results and biological causality.

## 4. NeuroProof Review Prompt (Linear-Response Sensitivity Scoring)
> Review `src/neuroos/proof/prioritizer.py`. Verify the exact analytical derivative $\partial v(\theta)/\partial W_{ij} = \frac{\alpha}{5}\operatorname{ReLU}(h^*_i(\theta))\,[(I+J(\theta))\tilde{g}_5(\theta)]_j$ under row-presynaptic convention (`h @ W`). Assess the limitations of ranking proofreading targets by linear drift sensitivity when real reconstruction differences ($s=1$) fail primarily via nonlinear bump loss ($81\%$ of starts).

## 5. NeuroExperiment Review Prompt (Dependence-Aware Statistics & EIG Design)
> Review `src/neuroos/experiment/design.py` against `STATISTICAL_ANALYSIS_PLAN.md` and `fixB_dependence_aware_stats.py`. Check: (a) whether `exact_unordered_pair_permutation` properly warns about shared-animal dependence when $n_{\text{pairs}} > n_{\text{animals}}$; (b) how to vectorize rank-based permutations to eliminate the 47.4 s bottleneck at $n=8$; and (c) whether `expected_information_gain` accurately computes $\mathbb{E}_{y|e}[\mathrm{KL}(p(\mathcal{H}|y,e)\|p(\mathcal{H}))]$.

## 6. NeuroReproduce Review Prompt (Epistemic Governance & Reference Boundary)
> Audit `AGENTS.md`, `src/neuroos/reproduce/manifest.py`, and `research/audit/MODULE_STATUS.md` against `HANDOFF_v3.pdf` and `PREREGISTRATION_V2.md`. Verify that withdrawn v2 claims ("pipeline $\approx$ fly", "refit rescues only filtering") and failed confirmatory hypotheses (H2, H3) are never misrepresented as established, and that all parity gates remain strict.
