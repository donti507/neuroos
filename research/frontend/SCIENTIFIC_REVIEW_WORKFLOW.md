# Scientific Review Workflow — NeuroReview (Phase 5K Track K)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`vault_review.py`](file:///e:/NeuroOS/src/neuroos/lab/vault_review.py) (`ScientificReviewManager`, `ScientificStatus`)

## Status Progression & Anti-Promotion Guard

- **Statuses:** `draft`, `exploratory`, `computationally_verified`, `submitted_for_review`, `internally_reviewed`, `independently_reproduced`, `experimentally_validated`.
- **Mandatory Guard:** `record_decision` raises `PermissionError` if any reviewer or automated test attempts to promote a result to `experimentally_validated` without independent biological experiment evidence (`tests/test_phase5k_lab.py`).
