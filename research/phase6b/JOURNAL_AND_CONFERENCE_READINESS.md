# Journal and Conference Readiness

## 1. Target Venues (Nature Methods / GigaScience / NeurIPS / Cosyne)

- **Strengths Ready for Submission:**
  - Exact mathematical reproducibility (`0.000482°` parity under `python -O`, `5.74e-11` FD Jacobian agreement, `0.0` mV `exp_euler` error).
  - Honest negative reporting (`H2`/`H3` `CONFIRMATORY_FAILED`, DANDI 000289 post-hoc noise calibration `calibration_improves_heldout: false`).
  - Strict epistemic provenance tagging (`EpistemicStatus`) preventing `IN_SILICO_CAUSAL` claims from being promoted to biological proof.
- **Required Before Full Manuscript Submission (Phase 6C):**
  - Intracellular patch-clamp NWB calibration (`P6A-F02`).
  - Fresh-seed (`seeds 3–5`) Stage 4d training & preregistered v3 confirmation (`P6A-F04`).
  - Containerized reproducible Docker build in a non-proxied / CA-provisioned CI runner (`P6A-F07`).
