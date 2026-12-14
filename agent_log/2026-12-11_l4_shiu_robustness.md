# Session Log: L4 Shiu Robustness (`l4-shiu-robustness`)

## Goal
Test whether the Shiu et al. (2024) sugar→MN9 LIF prediction on FlyWire v783 survives realistic connectome errors (`weight_dependent_dropout` with empirical curve, `transmitter_sign_flip`, `asymmetric_input_loss`, and all three combined) using TOST + BH verdicts (`margin = 2.2` Hz, `status = EXPERIMENTAL`), plus document the 30 missing strong (`>40`) `mcns -> fafb` type pairs in `docs/CALIBRATION.md`.

## Acceptance Criteria
1. `scripts/l4_shiu_robustness.py` runs the 4 perturbation conditions (10 seeds each, `r_poi=200` Hz, 21 sugar GRNs, 30 trials) using `neuroos.adapters.lif_shiu`, `neuroos.perturb`, and `neuroos.report.verdict` (`margin = 2.2` Hz, `ROBUST` / `FRAGILE` / `INCONCLUSIVE`, `status = "EXPERIMENTAL"`).
2. Prints estimated runtime before starting and supports `--dry-run` (tiny synthetic circuit, 1 seed, fast in CI).
3. Records MN9 rate and top-50 responder rates per seed in `report.json` and `report.html`.
4. `docs/CALIBRATION.md` lists all 30 strong (`>40`) type pairs missing in `fafb`, flagging those touching the 17 unmatched B neurons' families.
5. `tests/test_l4_shiu_robustness.py` passes `--dry-run` under `python -O` with zero `assert` in `src/`.

## Files Changed
- `scripts/l4_shiu_robustness.py`
- `tests/test_l4_shiu_robustness.py`
- `docs/CALIBRATION.md`

## Verification Commands & Outcomes
- `.venv/bin/python -O -m pytest tests/test_l4_shiu_robustness.py`: `1 passed`.
