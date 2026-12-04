# Complete 16-Step Research Workflow Demonstration (Phase 5K Track O)

**Epistemic Status:** `EXPLORATORY` / `IN_SILICO_CAUSAL`  
**Function:** `run_unified_research_workflow` ([`ecosystem.py`](file:///e:/NeuroOS/src/neuroos/lab/ecosystem.py))  
**Endpoint:** `POST /api/v1/lab/unified-demo`

## Executed Steps (Verified in `tests/test_phase5k_lab.py` & `verify_phase5k_e2e.py`)

1. Register PI (`dr_compass`) & create organization (`FlyCompassLab`).
2. Create persistent project (`FAFB Delta7 Ablation Study`).
3. Load `fafb` and extract 24-neuron subnetwork.
4. Generate ranked hypothesis (`circuit_functionality`).
5. Create & approve `neural_ablation` protocol v1.
6. Evaluate compute resources (`NeuroScheduler`).
7. Execute persistent simulation job (`job_state: COMPLETED`).
8. Run baseline vs. 3-neuron silencing perturbation (`run_perturbation_experiment`).
9. Run `evaluate_scientific_reliability` (`confirmatory_eligible: False`).
10. Generate traceable Markdown/LaTeX/HTML/BibTeX report.
11. Submit & conduct internal review (`review_status: internally_reviewed`).
12. Archive reproducibility bundle in `ArtifactVault` with 64-char SHA-256 hash.

*Limitation: Uses exploratory LIF parameters on a 24-neuron FAFB subnetwork; not an experimentally calibrated biological prediction.*
