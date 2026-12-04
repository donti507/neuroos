# Cloud Execution Architecture — NeuroCloud (Phase 5J Track H)

**Epistemic Status:** `EXPLORATORY` (Opt-In Provider Templates; Externally Unverified)  
**Module:** [`hpc_cloud.py`](file:///e:/NeuroOS/src/neuroos/compute/hpc_cloud.py) (`CLOUD_PROVIDER_TEMPLATES`, `verify_worker_hmac`)  
**API:** `GET /api/v1/compute/cloud/templates`

## Provider Templates & Safety

- **Supported Templates:** `linux_gpu` (`https_json_worker_v1`), `aws`, `azure`, `gcp`, and `kubernetes`.
- **Opt-In Only:** All cloud providers are marked `opt_in_template_untested_external`. NeuroOS never creates billable GPU instances, exposes unauthenticated endpoints, or fabricates cloud pricing/results.
- **Worker Authentication:** `verify_worker_hmac` verifies HMAC-SHA256 signatures using `hmac.compare_digest` (`tests/test_phase5j_compute.py`).
