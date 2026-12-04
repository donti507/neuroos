# NeuroOS Phase 5H — Scientific AI Architecture

## 1. Provider-Independent Assistant (`src/neuroos/ai/assistant.py`)
- **Deterministic Mode (Default):** Zero external network calls; routes scientific queries through `ScientificKnowledgeBase` + `RestrictedToolRegistry` and visibly separates **Retrieved Evidence**, **Computed Tool Executions**, and **Inference Notes**.
- **Local Ollama Mode:** Connects to `http://127.0.0.1:11434/api/chat` (verified live on host with `nexus-qwen:latest`, `nomic-embed-text:latest`, `deepseek-r1:14b`, `qwen3.5:9b`) with zero external data transfer.
- **OpenAI-Compatible External Mode:** Blocked (`403 FORBIDDEN`) unless `external_authorized=True` and explicit environment credentials are configured.

## 2. Hybrid Knowledge & Citation Verification (`src/neuroos/ai/knowledge.py`)
- Indexes `AGENTS.md`, `SCIENTIFIC_CAPABILITY_MATRIX_V2.md`, `ANATOMICAL_PROVENANCE_REPORT.md`, `NEURON_MODEL_REFERENCE.md`, `SCALABILITY_BENCHMARKS.md`, `GPU_CPU_EQUIVALENCE_REPORT.md`, and `VERIFIED_CITATIONS` using `TfidfVectorizer` + keyword scoring.
- Wraps all retrieved text with `untrusted_content_notice` and sanitizes injection patterns (`sanitize_untrusted_text`).
- `verify_citation()` rejects unverified/fabricated references (`FakeAuthor et al. 2099` -> `verified: false`).
