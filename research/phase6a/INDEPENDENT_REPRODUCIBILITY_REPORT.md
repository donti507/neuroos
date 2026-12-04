# Independent Reproducibility Report (Phase 6A)

**Evidence:** [`datasets_ai_security_repro.json`](file:///e:/NeuroOS/research/phase6a/evidence/datasets_ai_security_repro.json), [`math_and_phase3_reaudit.json`](file:///e:/NeuroOS/research/phase6a/evidence/math_and_phase3_reaudit.json)

- **`python -O` Parity Gate:** `46/46` passed (`max_abs_diff_deg = 0.000482°`).
- **AST Mutation Probe (`neuroos.ai.evidence.holm_bonferroni`):** `2` mutants tested, `1` killed (`kill_rate = 0.5`, finding `P6A-F06`).
- **Trace Coverage (`src/neuroos/twin/simulator.py`):** `71` lines executed under `verify_reference_parity` alone (~347 non-empty lines total; remaining functions covered by `test_phase3_1_remediation.py`).
- **Isolated Clean Environment:** `pytest_cov`, `coverage`, `mutmut`, `brian2`, `pip_audit` not installed; reproducible offline execution verified via `PYTHONPATH=src`.
