# Scientific Artifact Versioning — NeuroVault (Phase 5K Track I)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`vault_review.py`](file:///e:/NeuroOS/src/neuroos/lab/vault_review.py) (`ArtifactVault`)

## Guarantees Verified (`tests/test_phase5k_lab.py`)

- **Content-Addressed Immutability:** Blobs are stored by SHA-256; repeat `artifact_id` writes create `version + 1` without overwriting historical outputs.
- **Organization Isolation:** `get_artifact` raises `PermissionError` on `org_id` mismatch.
- **Integrity & Backup:** `verify_integrity` recomputes SHA-256 from disk; `export_backup_bundle` exports organization-scoped archival bundles.
