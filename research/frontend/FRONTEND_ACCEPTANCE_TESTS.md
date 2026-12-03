# Frontend Acceptance Tests & Regression Gates (Phase 5A)

1. **Preserved ConnectomeTwin Gates (Zero Regression):**
   - `node connectometwin/tests/*.test.mjs`: **137/137** unit tests pass.
   - `pytest references/connectometwin/connectometwin/tests/test_anatomy.py`: **9/9** importer/SWC/`CTSK0001` tests pass.
   - `self-check.html` / `/api/v1/reproduce/verify`: **46/46** `reference.json` cases within `±0.05°`.
2. **NeuroOS Backend & Parity Gates:**
   - `python -m pytest -v`: **53/53** tests pass (including Phase 3.1/3.2 remediation & Phase 4 FastAPI `/api/v1` integration tests).
3. **Phase 5B Frontend Acceptance Gates (Vitest + Playwright):**
   - **Theme & Contrast:** Light and dark themes pass WCAG AA `>= 4.5:1` text contrast; zero console errors or external network leaks.
   - **Anatomical Integrity:** FlyWire `fafb` loads all 433 skeletons (511,265 full / 130,607 overview segments) with SHA-256 match; selecting `mcns`, `hemibrain`, or `banc` displays explicit missing-anatomy notice and never substitutes FlyWire skeletons.
   - **Epistemic Labelling:** Every `NeuroTrust` H1/M1/M5, `NeuroProof`, `NeuroExperiment`, and `NeuroCausal` view displays its `EpistemicStatus` badge and `is_validated_capability=False` / biological disclaimer.
   - **Exports & Reproducibility:** SWC, CSV, JSON, PNG, SVG, and `ProvenanceManifest` exports validate against schemas and preserve `bodyId`s as exact strings.
   - **GPU Disposal & Performance:** Switching workspaces 20× shows zero WebGL context loss and bounded `renderer.info.memory` geometries/textures; 3D orbit meets frame-time budget.
