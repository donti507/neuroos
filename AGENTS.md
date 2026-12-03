# NeuroOS Scientific & Engineering Standards (`AGENTS.md`)

## 1. Repository & Reference Integrity
- **Read-Only Reference Boundary:** Never modify, move, or overwrite any file inside `references/` (`2610.29205v2.pdf`, `HANDOFF_v3.pdf`, `references/chessfly/`, `references/connectometwin/`). All NeuroOS code lives under `src/neuroos/` and `tests/`.
- **No Fabricated Results:** Never generate placeholder scientific results, synthetic substitutes for missing biological recordings, or unverified numbers. Raise explicit `NotImplementedError` or `FileNotFoundError` when required data or external APIs are unavailable.

## 2. Epistemic Rigor & Provenance
- Every numerical output, diagnostic report, and benchmark artifact must carry an explicit `EpistemicStatus`:
  - `ESTABLISHED_V2`: Published in arXiv:2610.29205v2 and surviving v3 audit.
  - `V3_AUDIT`: Revised or withdrawn by v3 Fixes A–C or Gap 3–4 analyses.
  - `CONFIRMATORY_PASSED`: Passed preregistered confirmatory criteria (e.g., Preregistration v2 H1).
  - `CONFIRMATORY_FAILED`: Failed preregistered confirmatory criteria (e.g., Preregistration v2 H2, H3).
  - `EXPLORATORY`: Post-hoc, unpreregistered, or pilot analyses (e.g., Pilot B integration, glomerulus averaging).
  - `IN_SILICO_CAUSAL`: Simulated perturbation/ablation inside a computational model; **never** equate to experimentally confirmed biological causality.
- Distinguish clearly between v2 claims (and withdrawn claims such as "pipeline ≈ fly" and "refit rescues only filtering") and v3 findings.

## 3. Mathematical & Implementation Standards
- **Single Source of Truth:** Reuse validated ChessFly/ConnectomeTwin formulations (`h <- 0.5*h + 0.5*(ReLU(h)@W + u)`, 2 micro-steps, spectral radius 0.9, presynaptic log-gains `exp(g)`). Do not duplicate simulation loops across modules.
- **Explicit Instability Reporting:** When computing Jacobian return-over-drift ratios, always report raw `|lambda_1|` and `|lambda_2|` and flag `|lambda_1| > 1.0` as amplitude-unstable rather than relying solely on clamped ratios.
- **Dependence-Aware Statistics:** Never treat seeds or directed connectome pairs as independent observations in hypothesis tests; use animal-clustered or exact pair-block permutations (Fix B).

## 4. Validation Gates
- All numerical changes must pass `pytest` parity against:
  - `references/connectometwin/connectometwin/web/data/reference.json` (46 cases within ±0.05°).
  - `references/chessfly/new_study/results_v3/` (`fixA_depth_matched.csv`, `fixB_stats.csv`, `confirm_h1_h3_summary.txt`).
- Keep functions small, typed, and documented with concise docstrings.

## 5. Git & Synchronization Workflow
- **Pull Before Development:** Always run `git fetch origin` and reconcile (`git pull --rebase origin main` or merge) before starting new development work.
- **Push After Tested Milestones:** Run the full `python -m pytest -v` gate and parity checks before committing and pushing completed milestones to `main`.
- **Safety & Hygiene:** Never force-push (`--force`) to `main`, never commit secrets, `.env` files, or large restricted datasets under `references/`.
