# Scientific Capability Matrix v3 (Phase 5H)

**Epistemic Status:** `ESTABLISHED_V2` / `V3_AUDIT` / `EXPLORATORY`

| Capability | Phase | Primary Module / Endpoint | Verification Status |
| --- | --- | --- | --- |
| 433-Neuron Compass Circuit & 46-Case Parity | 5A–5D | Core ChessFly / ConnectomeTwin parity suite | Preserved (`pytest`) |
| 78 Anatomical Neuropil Meshes | 5B–5F | Anatomical registry & Three.js renderer | Preserved |
| Whole-Brain FAFB v783 Index (`139,255` neurons, `79` neuropils) | 5F | Whole-brain index & `whole_brain_stats` | Verified (`E2E_PHASE5H_OK`) |
| BioLab Single-Cell & Network Simulator | 5G | BioLab simulator & Phase 5G API | Preserved |
| NeuroAI Scientific Assistant (`deterministic`, local `ollama`, gated `openai_compatible`) | 5H | [`assistant.py`](file:///e:/NeuroOS/src/neuroos/ai/assistant.py), `/api/v1/ai/query` | Verified (`tests/test_phase5h_ai.py`, `E2E_PHASE5H_OK`) |
| Knowledge Base & Citation Verifier | 5H | [`knowledge.py`](file:///e:/NeuroOS/src/neuroos/ai/knowledge.py), `/api/v1/ai/knowledge/*` | Verified (`tests/test_phase5h_ai.py`) |
| Hypothesis Generation & Ranking (11 fields + non-prob disclaimer) | 5H | [`hypothesis.py`](file:///e:/NeuroOS/src/neuroos/ai/hypothesis.py), `/api/v1/ai/hypotheses` | Verified (`tests/test_phase5h_ai.py`) |
| Automated Experiment Planner & DAG Executor | 5H | [`auto_experiment.py`](file:///e:/NeuroOS/src/neuroos/ai/auto_experiment.py), `/api/v1/ai/auto-experiment/*` | Verified (`tests/test_phase5h_ai.py`) |
| NeuroFit Parameter Calibration (`differential_evolution` & `random_search`) | 5H | [`neurofit.py`](file:///e:/NeuroOS/src/neuroos/ai/neurofit.py), `/api/v1/ai/fit` | Verified (`tests/test_phase5h_ai.py`) |
| NeuroPredict Surrogate & OOD Uncertainty | 5H | [`neuropredict.py`](file:///e:/NeuroOS/src/neuroos/ai/neuropredict.py), `/api/v1/ai/predict` | Verified (`tests/test_phase5h_ai.py`, Notebook 11) |
| NeuroDiscover Modularity, Bottlenecks & 2-Motifs | 5H | [`neurodiscover.py`](file:///e:/NeuroOS/src/neuroos/ai/neurodiscover.py), `/api/v1/ai/discover` | Verified (`tests/test_phase5h_ai.py`, Notebook 11) |
| NeuroOptimizer (`Random Search` vs `GP-LCB` + multi-fidelity Spearman) | 5H | [`neurooptimizer.py`](file:///e:/NeuroOS/src/neuroos/ai/neurooptimizer.py), `/api/v1/ai/optimize` | Verified (`tests/test_phase5h_ai.py`, Notebook 11) |
| Intelligent Compute Scheduler (`cpu` vs `cuda`) | 5H | [`scheduler.py`](file:///e:/NeuroOS/src/neuroos/ai/scheduler.py), `/api/v1/ai/schedule` | Verified (`task-1818`, `E2E_PHASE5H_OK`) |
| Evidence & Reliability Audit (`holm_bonferroni`, Fix B `K=4`, anti-promotion) | 5H | [`evidence.py`](file:///e:/NeuroOS/src/neuroos/ai/evidence.py), `/api/v1/ai/evidence/audit` | Verified (`tests/test_phase5h_ai.py`) |
| Docker Image Build (`neuroos-phase5h:verify`) | 5H | `Dockerfile` | **Blocked** (`auth.docker.io` `x509` proxy CA) |
