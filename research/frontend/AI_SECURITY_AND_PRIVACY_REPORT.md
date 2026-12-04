# AI Security and Privacy Report

**Epistemic Status:** `EXPLORATORY` (Engineering Verification)  
**Modules:** [`security.py`](file:///e:/NeuroOS/src/neuroos/ai/security.py), [`assistant.py`](file:///e:/NeuroOS/src/neuroos/ai/assistant.py), [`auto_experiment.py`](file:///e:/NeuroOS/src/neuroos/ai/auto_experiment.py), [`app.py`](file:///e:/NeuroOS/src/neuroos/api/app.py)

## 1. Controlled Tool Execution & Sandboxing

- **`RestrictedToolRegistry` (`security.py`):** Exposes an explicit allowlist of NeuroOS computational tools to `NeuroAIAssistant`. Arbitrary shell execution, unrestricted filesystem writes, and unapproved network calls are excluded from the registry.
- **Prompt-Injection Defense:** `sanitize_untrusted_text` strips/neutralizes untrusted prompt-injection payloads before tool dispatch or synthesis.
- **Immutable Audit Trail:** Every AI tool invocation and query is appended as structured JSONL to `ai_audit.jsonl`.

## 2. Provider Privacy & External Authorization Gate

`NeuroAIAssistant` supports three execution backends, inspected and verified in `tests/test_phase5h_ai.py` and `verify_phase5h_e2e.py`:

| Provider | Network Scope | Authorization Policy | Observed Status |
| --- | --- | --- | --- |
| `deterministic` | Local in-process | Always available | Verified in `pytest` & Edge CDP E2E (`E2E_PHASE5H_OK`) |
| `ollama` (local) | `http://127.0.0.1:11434` | Local loopback only | Verified live models: `nexus-qwen:latest`, `nomic-embed-text:latest`, `deepseek-r1:14b`, `qwen3.5:9b` |
| `openai_compatible` | External API | Blocked unless `external_authorized=True` | `PermissionError` mapped to HTTP `403 FORBIDDEN` in `app.py` |

## 3. Human-in-the-Loop Budget & Execution Gate

`execute_experiment_plan` in [`auto_experiment.py`](file:///e:/NeuroOS/src/neuroos/ai/auto_experiment.py) enforces `max_budget_runs` and pauses in `awaiting_approval` when human approval is required before executing costly or multi-step computational plans.
