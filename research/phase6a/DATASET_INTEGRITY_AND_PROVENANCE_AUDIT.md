# Dataset Integrity and Provenance Audit (Phase 6A)

**Evidence:** [`datasets_ai_security_repro.json`](file:///e:/NeuroOS/research/phase6a/evidence/datasets_ai_security_repro.json)

- **FlyWire FAFB v783 Whole-Brain Index (`wb_index.db`):** `139,255` proofread neurons across `79` neuropils (`14,340,096` bytes).
  - **Strict Coverage Boundary:** Only **`433`** central-complex neurons (`0.311%`) have local neuron-to-neuron adjacency and simulation parity; **`138,822`** are anatomically/neuropil-indexed only (`anatomically_explorable_only`).
- **Drosophila `mcns`, `hemibrain`, `banc`:** Local CX subnetworks only (`has_skeletons=False`, never substituted with FAFB skeletons).
- **Non-Drosophila Adapters (*C. elegans*, Zebrafish, Mouse, Human):** All 4 enforce `FileNotFoundError` when uncached locally (`BLOCKED_BY_MISSING_EVIDENCE`).
