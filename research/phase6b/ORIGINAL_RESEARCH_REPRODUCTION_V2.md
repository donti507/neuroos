# Original Research Reproduction V2

## 1. Parity Against ConnectomeTwin (`reference.json`)

- **46-case reference parity**: Verified under both standard `python` and `python -O` (assertion-stripped mode) via `verify_reference_parity(ChessFlyZipAdapter('references'), 0.05)`.
- All 46 cases match `references/connectometwin/connectometwin/web/data/reference.json` within $\pm 0.05^\circ$.

## 2. Parity Against ChessFly v3 Audit Artifacts

- Preserved and re-verified against `references/chessfly/new_study/results_v3/`:
  - `fixA_depth_matched.csv`
  - `fixB_stats.csv`
  - `confirm_h1_h3_summary.txt`
- Epistemic distinction between `ESTABLISHED_V2`, `V3_AUDIT`, `CONFIRMATORY_PASSED` (`H1`), and `CONFIRMATORY_FAILED` (`H2`, `H3`) remains strictly enforced.

## 3. Phase 6B Precision Note

- With `P6A-F01` remediated, `jacobian_spectrum(..., mode="chain_rule_2step", bias_u=p.bv)` resolves the `0.0317` $|\lambda_1|$ discrepancy observed on FAFB state 0 (`1.000846` under `equilibrium_j1_sq` vs `0.969110` under `chain_rule_2step` and central FD).
