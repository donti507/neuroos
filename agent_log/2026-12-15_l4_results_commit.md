# 2026-12-15 — Commit L4 Kaggle results

Goal: store the L4 Shiu robustness reports in the repo so the numbers are reproducible and citable.

Acceptance criteria:
- Valid Kaggle reports committed under results/l4_shiu/ with SHA-256 sums.
- docs/L4_RESULTS.md generated from those files only (no hand-typed numbers); --check mode for CI.
- Tests recompute a mean independently and verify checksums; pass under python -O.

Files: results/l4_shiu/**, scripts/summarize_l4_results.py, docs/L4_RESULTS.md, tests/test_l4_results_summary.py.
Excluded: the 2026-12-15 per-edge attribution run (superseded by PR #33).
Verification: python -O -m pytest tests/test_l4_results_summary.py (4 passed).
Status: EXPERIMENTAL.
