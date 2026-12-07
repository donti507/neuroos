# NeuroOS Scientific & Engineering Standards (`AGENTS.md`)

## 1. Workflow & Session Rules
- **One Issue Per Task:** Each task addresses a single scoped issue with acceptance criteria written first before implementation.
- **Session Logging:** Log every session (goal, acceptance criteria, files changed, verification commands, and outcomes) in `agent_log/`.
- **Read-Only Reference & Preregistration Boundary:** Never modify, move, or overwrite any file inside `reference/`, `references/`, or `prereg/` (`2610.29205v2.pdf`, `HANDOFF_v3.pdf`, `references/chessfly/`, `references/connectometwin/`). CI must fail if any file in those directories changes.

## 2. Epistemic Status & Evidence Discipline
- **Allowed Status Labels:** Use only `VERIFIED`, `EXPERIMENTAL`, `NEGATIVE`, and `SYNTHETIC_DEMO` for new outputs, documentation, and module/claim classifications. Never use `CONFIRMATORY` in new work or documentation.
- **No Hard-Coded Numeric Results:** Never hard-code numeric scientific results; every reported number must be computed directly from input files or live model execution.
- **Independent Verification:** Every scientific function must be tested against an independent calculation (analytical closed form, finite differences, or external reference table), never against its own output.
- **No `assert` for Runtime Validation:** Never use `assert` for input or runtime validation in `src/`; raise named Python exceptions (`ValueError`, `KeyError`, `FileNotFoundError`, `NotImplementedError`, `PermissionError`). This no-`assert` rule applies to validation code in `src/`, not to `pytest` tests. All validation and tests must pass under `python -O`.

## 3. Module Tiers (`NEUROOS_EXPERIMENTAL`)
- **CORE:** `NeuroTwin` (rate model), `NeuroTrust`, `NeuroProof`, `NeuroExperiment`, `NeuroReproduce`, `NeuroCausal`.
- **EXPERIMENTAL:** `BioLab`, `ComparativeLab`, `ComputeLab`, `LabHub`, `NeuroAI`, `NeuroStudio`, `NeuroVault`, `NeuroReview`, `NeuroNotebook`, whole-brain explorer, extensions.
- `NEUROOS_EXPERIMENTAL` defaults to **off** (`0`). When off, experimental API routes return HTTP `404` and experimental frontend tabs are hidden. Every experimental output carries status `EXPERIMENTAL`.

## 4. Mathematical & Implementation Standards
- **Single Source of Truth:** Reuse validated ChessFly/ConnectomeTwin formulations (`h <- 0.5*h + 0.5*(ReLU(h)@W + u)`, 2 micro-steps, spectral radius 0.9, presynaptic log-gains `exp(g)`).
- **Explicit Instability Reporting:** Report raw `|lambda_1|` and `|lambda_2|` and flag `|lambda_1| > 1.0` as amplitude-unstable.
- **Dependence-Aware Statistics:** Use animal-clustered or exact pair-block permutations (`Fix B`); never treat seeds or directed connectome pairs as independent observations.

## 5. Git & Synchronization Workflow
- **Safety & Hygiene:** Never force-push (`--force`) to `main`, never commit secrets, `.env` files, or large restricted datasets under `references/`.
