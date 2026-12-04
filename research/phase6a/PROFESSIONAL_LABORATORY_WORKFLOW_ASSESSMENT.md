# Professional Laboratory Workflow Assessment (Phase 6A)

| Lab Workflow | NeuroOS Capability | Adoption Blocker / Required Real Data |
| --- | --- | --- |
| Connectome exploration & CX parity | `VERIFIED` (FAFB 139k index + 433 CX) | Whole-brain edge table requires external Codex download |
| Electrophysiology & model calibration | `NUMERICALLY_VERIFIED_ONLY` | Needs patch-clamp / NWB calibration data |
| Statistical hypothesis testing | `VERIFIED` (Fix B, TOST, Holm) | $K=4$ archived flies limits statistical power |
| Collaborative review, Vault & Reports | `VERIFIED` (SQLite, `scrypt`, DAG) | External PostgreSQL, SSO, and Docker CA unverified |
