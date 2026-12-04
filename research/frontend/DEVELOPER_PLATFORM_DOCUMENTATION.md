# Developer Platform Documentation (Phase 5K Track M)

**Epistemic Status:** `EXPLORATORY`  
**REST API:** [`src/neuroos/api/app.py`](file:///e:/NeuroOS/src/neuroos/api/app.py) (`/api/v1/*`, OpenAPI `/docs`)  
**Python SDK:** [`src/neuroos/sdk/client.py`](file:///e:/NeuroOS/src/neuroos/sdk/client.py) (`NeuroOSClient`)

## Quick-Start & Compatibility

- **Start Local Server:** `.\deploy\start_neuroos.ps1 -Port 8000 -CpuOnly`
- **Python SDK Example:**
  ```python
  from neuroos.sdk import NeuroOSClient
  client = NeuroOSClient("http://127.0.0.1:8000")
  print(client.lab_protocol_templates())
  print(client.lab_unified_demo())
  ```
- **API Groups:** `/api/v1/{twin,trust,causal,proof,experiment,reproduce}`, `/api/v1/anatomy/*`, `/api/v1/whole-brain/*`, `/api/v1/biophys/*`, `/api/v1/ai/*`, `/api/v1/multispecies/*`, `/api/v1/compute/*`, and `/api/v1/lab/*`.
