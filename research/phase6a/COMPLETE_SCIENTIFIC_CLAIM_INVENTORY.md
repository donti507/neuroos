# Complete Scientific Claim Inventory (Phase 6A)

| ID | Claim | Source | Verification Status | Evidence |
| --- | --- | --- | --- | --- |
| **CLM-01** | Reconstruction differences rival individual fly differences (depth-matched detector ~62% of min between-fly diff) | `2610.29205v2.pdf`, `HANDOFF_v3.pdf` | `VERIFIED` | `fixA_depth_matched.csv`, `test_neurotrust.py` |
| **CLM-02** | ConnectomeTwin 46-case simulation parity within ±0.05° | `reference.json` | `VERIFIED` | `verify_reference_parity`: `46/46`, `0.000482°` |
| **CLM-03** | H1 slow-subspace drift predicts 200-step drift at $s=0.02$ in 3/4 flies (FAFB, mCNS, BANC) | `confirm_h1_h3_summary.txt` | `PARTIALLY_VERIFIED` | Pooled $r=0.842$, hemibrain $r=0.775 < 0.80$ |
| **CLM-04** | H2 drift predictor ranks post-refit failure | `confirm_h2_summary.txt` | `CONTRADICTED` | $\rho=0.125$, Holm $p=0.783$ (FAILED) |
| **CLM-05** | H3 spectral radius predicts bump loss ($\text{AUC} \ge 0.70$) | `confirm_h1_h3_summary.txt` | `CONTRADICTED` | Pooled $\text{AUC}=0.675$ (FAILED) |
| **CLM-06** | BioLab & Multi-Species LIF/AdEx/Izhikevich/HH models match numerical ODEs | `biophys/engine.py` | `NUMERICALLY_VERIFIED_ONLY` | `numerical_bio_gpu_audit.json` (`BIOLOGICALLY_UNVALIDATED`) |
| **CLM-07** | *C. elegans*, Zebrafish, Mouse, Human connectome data integrated | `multispecies/registry.py` | `BLOCKED_BY_MISSING_EVIDENCE` | `FileNotFoundError` enforced locally |
| **CLM-08** | SLURM HPC, Cloud, PostgreSQL, Institutional SSO | `compute/`, `lab/` | `EXTERNALLY_UNVERIFIED` | Local templates/tests only |
