# Reconstruction Uncertainty and Causal Audit (Phase 6A)

- **NeuroTrust (`wiring_map_distance`, `slow_subspace`):** Quantifies differences between deterministic reconstruction variants (`fafb`, `mcns`, `hemibrain`, `banc`, `fafb_buhmann`) and depth-matched detector effects (~62% of min between-fly difference). Does **not** propagate posterior synapse-level probabilistic uncertainty unless multiple variants are supplied.
- **NeuroProof (`score_synapse_drift_sensitivity`, `audit_release_diff`):** Enforces same-fly `fly_id` alignment; `verify_sensitivity_nonlinear_fd` documents ~12.4% linear vs nonlinear truncation discrepancy on `fafb`.
- **NeuroCausal (`run_silencing_intervention`):** Strictly `IN_SILICO_CAUSAL` with matched-count random controls (`75.55°` random vs `69.49°` Delta7 on `fafb`), proving computational perturbation only, never biological causality.
