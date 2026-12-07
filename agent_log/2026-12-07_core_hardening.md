# Agent Session Log — 2026-12-07 (`core-hardening`)

## Issue
Harden NeuroOS core/experimental separation on branch `core-hardening` without deleting any existing code or features, and without fixing scientific bugs in this task.

## Acceptance Criteria (Written First)
1. Branch `core-hardening` exists and diverges cleanly from `main` (`2acc574`).
2. `AGENTS.md` codifies the 7 core-hardening rules (one issue per task, `reference/`/`prereg/` read-only, `VERIFIED`/`EXPERIMENTAL`/`NEGATIVE`/`SYNTHETIC_DEMO` status labels, no hard-coded numeric results, independent calculation tests, no `assert` for validation / `python -O` compatibility, and `agent_log/` logging).
3. `NEUROOS_EXPERIMENTAL` defaults to off (`0`). With it off, all experimental API routes (`/whole-brain/`, `/biophys/`, `/ai/`, `/multispecies/`, `/compute/`, `/lab/`, `/benchmarks/`) return `404`, and experimental frontend tabs (`BioLab`, `NeuroAI`, `ComparativeLab`, `ComputeLab`, `LabHub`, `Anatomy Explorer` / whole-brain explorer) are hidden.
4. With `NEUROOS_EXPERIMENTAL=1`, experimental API outputs carry status `EXPERIMENTAL`.
5. `README.md` and `docs/` contain no claims of whole-brain simulation or RTX 5070 whole-brain timings, while all code is preserved.
6. `docs/STATUS.md` documents every module (`CORE` vs `EXPERIMENTAL`), its tests, and known open issues.
7. Full `pytest` suite, `python -O` parity/hardening tests, and `frontend` production build (`npm run build`) pass and are reported.

## Verification Outcomes
- **Frontend Build (`cd frontend; npm run build`):** Passed (`tsc --noEmit && vite build`, 1641 modules, `7.57s`).
- **Full `pytest` Suite (`python -m pytest -v`):** `91 passed, 3 failed, 4 warnings in 1334.75s (0:22:14)`.
  - All 3 `test_core_hardening.py` tests passed (`404` when `NEUROOS_EXPERIMENTAL` off, `EXPERIMENTAL` status when `1`, docs/AGENTS checks).
  - The 3 failures (`test_delta7_silencing_positive_control`, `test_ripser_h1_persistent_homology_validated`, `test_m2_ring_geometry_h1_and_random_control`) all stem from Windows Application Control blocking the `pyRipser` `.pyd` DLL (`ImportError: DLL load failed while importing pyRipser: An Application Control policy has blocked this file.`).
