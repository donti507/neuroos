# Scientific Capability Matrix v4 (Phase 5I)

**Epistemic Status:** `ESTABLISHED_V2` / `V3_AUDIT` / `EXPLORATORY`

| Capability | Status Classification | Scope / Verification Notes |
| --- | --- | --- |
| Drosophila 433-neuron compass parity (`fafb`, `mcns`, `hemibrain`, `banc`) | **Implemented and verified** | 46-case ConnectomeTwin parity + Fix A/B v3 + `13_cross_reconstruction_drosophila.ipynb` |
| FAFB v783 whole-brain index (`139,255` neurons, `79` neuropils) | **Implemented and verified** | `wb_index.db` + `test_phase5f_whole_brain.py` |
| Universal Connectome Schema (Parquet, Arrow IPC, SQLite, SWC, unit conversion) | **Implemented and verified** | `tests/test_phase5i_multispecies.py` |
| Large-data engineering (chunking, mmap, SHA-256, auth gate) | **Implemented and verified** | `tests/test_phase5i_multispecies.py` |
| Comparative connectomics & cross-modality guards | **Implemented and verified** | `tests/test_phase5i_multispecies.py` + `13`–`14` notebooks |
| Multi-species chemical + gap-junction simulation | **Implemented but scientifically unvalidated** | Biophysical & gap-junction coupling verified; parameters are generic (`EXPLORATORY_BIOLOGICAL_MODEL`) |
| ComparativeLab (5I) React workspace & REST API / SDK | **Implemented and verified** | `npm run build` (`3.30s`), `TestClient` + live server API checks |
| Phase 5H optimizer proxy-rejection & comparative AI guards | **Implemented and verified** | `tests/test_phase5i_multispecies.py` + Notebook `17` |
| *C. elegans* OpenWorm/Cook2019/Witvliet2021 adapter | **Blocked by external data** | Adapter & schema verified on fixture; external files not cached locally (`FileNotFoundError`) |
| Zebrafish Z-Brain / ZBB 2.0 adapter | **Blocked by external data** | Registry & modality guard verified; ~5.9 GB Zenodo archive not cached locally |
| Mouse MICrONS / Allen Cell Types bounded adapter | **Blocked by external data** | Bounded `max_nodes=5000` adapter verified; external volumes not cached locally |
| Human H01 temporal cortex bounded adapter | **Blocked by external data** | Modality & anti-whole-brain guards verified; 1.4 PB H01 volume not cached locally |
| Docker container build (`neuroos-phase5h/5i`) | **Blocked by external network/CA** | `auth.docker.io` `x509: certificate signed by unknown authority` in Docker Desktop VM |
