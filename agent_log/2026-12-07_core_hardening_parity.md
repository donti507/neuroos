# Agent Session Log — 2026-12-07 (`core-hardening` Parity & `SimResult` Refactor)

## Issue
Separate `SimResult.readout_amp_ratio_flag` from ChessFly `bump_lost_mask` (`bump_lost_vs_settled_ring`), enforce `bump_lost` failure in `verify_reference_parity`, and commit the 46 public ConnectomeTwin reference cases under `references/` with a SHA-256 manifest.

## Acceptance Criteria (Written First)
1. `SimResult.bump_lost_mask` is renamed to `readout_amp_ratio_flag` everywhere in `src/`, `tests/`, and `API`; `SimResult.bump_lost_mask` (`np.ndarray | None = None`) represents ONLY the ChessFly `bump_lost_vs_settled_ring` definition. No old `readout_amp_ratio` misuse remains.
2. `verify_reference_parity` in `src/neuroos/reproduce/manifest.py` fails a case (`passed=False`) if `bump_lost` (ChessFly `bump_lost_vs_settled_ring` definition) differs from the reference value, not just records it.
3. The 46 public ConnectomeTwin reference cases (`reference.json`, `maps.json`, and the 7 network JSONs) are tracked under `references/connectometwin/connectometwin/web/data/` unmodified, accompanied by `references/connectometwin/SHA256SUMS.txt`.
4. All 46 parity cases pass both under normal `python` and under `python -O`, and new tests written first pass.

## Verification Outcomes
- **Grep check:** Zero remaining uses of `SimResult.bump_lost_mask` as readout amplitude ratio or `readout_amp_vs_cue_end`.
- **Parity Gate (normal `python`):** `46 / 46` passed (`max_abs_diff_deg = 0.0004824224993278392`).
- **Parity Gate (`python -O`):** `46 / 46` passed (`max_abs_diff_deg = 0.0004824224993278392`).
- **Targeted Tests (`python -O`):** `4 passed` (`test_simresult_readout_flag_distinct_from_chessfly_bump_lost`, `test_parity_gate_fails_on_bump_lost_mismatch`, `test_connectometwin_sha256_manifest`, `test_c2_bump_lost_vs_settled_ring_definition`).
