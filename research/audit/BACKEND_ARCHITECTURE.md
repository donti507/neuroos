# NeuroOS Phase 4: Backend Architecture (`/api/v1`)

**Version:** `0.3.2`  
**Entrypoint:** `neuroos.api.create_app(references_dir="references", cache_dir=".neuroos_cache")`

---

## 1. Layered Architecture

```
HTTP / OpenAPI (/api/v1/*, /docs, /openapi.json)
  ├── schemas.py    — Strict Pydantic v2 request/response contracts (extra="forbid")
  ├── jobs.py       — ResultCache (SHA-256 disk JSON) + JobManager (ThreadPoolExecutor + SQLite jobs.db) + resolve_device()
  ├── app.py        — Versioned APIRouter (/api/v1), dataset registry, 6 module endpoints, error handlers
  └── contracts.py  — Stateless NeuroOSBackend facade with in-memory graph/param caching
```

---

## 2. Versioned Endpoint Inventory (`/api/v1`)

| Method & Path | Tag | Epistemic / Validation Tier | Description |
|---|---|---|---|
| `GET /api/v1/health` | `Health` | Infrastructure | Liveness check & `resolve_device("auto")` (`cpu` / `cuda`) |
| `GET /api/v1/datasets` | `Datasets` | `ESTABLISHED_V2` | Lists all 9 archived connectomes + checksums |
| `GET /api/v1/datasets/{version}` | `Datasets` | `ESTABLISHED_V2` | Neuron/edge/synapse/family counts for a connectome |
| `POST /api/v1/twin/simulate` | `NeuroTwin` | `validated_parity` (`is_validated_capability=True`) | 40/200-step hold & transplant + settled-ring bump loss |
| `POST /api/v1/trust/analyze` | `NeuroTrust` | `exploratory` (`is_validated_capability=False`) | Distance decomposition (`ESTABLISHED_V2`) + H1/M1/M5 (`EXPLORATORY`) |
| `POST /api/v1/causal/intervene` | `NeuroCausal` | `in_silico_causal` (`is_validated_capability=False`) | In-silico silencing + geometry + optional matched random controls |
| `POST /api/v1/proof/prioritize` | `NeuroProof` | `exploratory` (`is_validated_capability=False`) | Analytical edge sensitivity ranking + `bodyId`-aligned release diff |
| `POST /api/v1/experiment/design` | `NeuroExperiment` | `exploratory` (`is_validated_capability=False`) | Hierarchical fly EIG ranking |
| `POST /api/v1/reproduce/verify` | `NeuroReproduce` | `validated_parity` (`is_validated_capability=True`) | 46-case ConnectomeTwin parity gate |
| `POST /api/v1/jobs` | `Jobs` | Async Execution | Submits any module run (`202 Accepted`), returns `job_id` |
| `GET /api/v1/jobs` | `Jobs` | Async Execution | Lists persisted jobs from `jobs.db` |
| `GET /api/v1/jobs/{job_id}` | `Jobs` | Async Execution | Polls job status (`queued`, `running`, `succeeded`, `failed`) |

---

## 3. Cross-Cutting Guarantees

- **Structured Error Handling:** `ParityError` → `422 PARITY_FAILURE`, `ValueError` → `400 INVALID_PARAMETER`, `KeyError` → `404 RESOURCE_NOT_FOUND`, `FileNotFoundError` → `404 DATASET_FILE_MISSING`, `NotImplementedError` → `501 NOT_IMPLEMENTED`, all serialized via `ErrorEnvelope`.
- **Caching & Persistence:** Deterministic SHA-256 `(module, payload)` disk JSON cache under `.neuroos_cache/results/` and SQLite job state persistence in `.neuroos_cache/jobs.db`.
- **Provenance:** Every module response attaches a `ProvenanceManifest` dictionary (`run_id`, `git_sha`, `git_dirty`, `python_version`, `package_versions`, `inputs`, `hyperparameters`, `epistemic_status`).
- **Epistemic Guardrails:** Only `NeuroTwin` (`simulate_hold` / `transplant_params`) and `NeuroReproduce` (`verify_reference_parity`) carry `is_validated_capability=True`. `NeuroTrust` H1/M1/M5, `NeuroProof` sensitivity, `NeuroExperiment` EIG, and `NeuroCausal` in-silico ablations explicitly set `is_validated_capability=False` and include capability notes/disclaimers.
