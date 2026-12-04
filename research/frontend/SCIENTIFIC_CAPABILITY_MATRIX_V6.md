# Scientific Capability Matrix v6 (Phase 5K)

**Epistemic Status:** `ESTABLISHED_V2` / `V3_AUDIT` / `EXPLORATORY`

| Capability | Classification | Verification / Scope |
| --- | --- | --- |
| Core 433-neuron ConnectomeTwin parity & Fix A/B v3 | **Implemented and verified** | 46-case parity gate in full `pytest` |
| FAFB v783 index (`139,255` neurons, `79` neuropils, 78 meshes) | **Implemented and verified** | `wb_index.db` + `test_phase5f_whole_brain.py` |
| BioLab, NeuroAI, ComparativeLab, ComputeLab | **Implemented and verified** | `pytest` + Edge E2E screenshots (`5g`–`5j`) |
| NeuroLab auth (`scrypt`), RBAC, org isolation, API keys | **Implemented and verified** | `tests/test_phase5k_lab.py` |
| NeuroProtocol, NeuroStudio DAG, NeuroVault, NeuroReport, NeuroReview | **Implemented and verified** | `tests/test_phase5k_lab.py` + `API_CHECK_5K_OK` |
| Unified 16-step collaborative E2E workflow & `LabHub (5K)` UI | **Implemented and verified** | `npm run build` (`3.29s`), `E2E_PHASE5K_OK` |
| Restricted NeuroNotebook (24 notebooks) & NeuroHub extensions | **Implemented and verified** | Allowlisted templates only (`auto_execute=False`) |
| Multi-species LIF + gap-junction simulation | **Implemented but scientifically unvalidated** | Generic exploratory parameters |
| SLURM script generation & Cloud provider templates | **Implemented but externally unverified** | Opt-in templates only (`submitted=False`) |
| Institutional OIDC/SSO & PostgreSQL multi-server DB | **Partially implemented** | Interfaces/SQLite WAL verified; external IdP/PG unverified |
| External *C. elegans*, Zebrafish, Mouse, Human raw volumes | **Blocked by external data** | Local adapters ready; external files not cached |
| Docker container image build | **Blocked by external infrastructure** | Host proxy CA (`exebox-cert-*.crt`) missing in Docker VM |
| True multi-GPU distributed simulation | **Not implemented** | Single RTX 5070 Laptop GPU workstation |
