# Laboratory Collaboration Architecture (Phase 5K Track B/D)

**Epistemic Status:** `EXPLORATORY`  
**Modules:** [`auth.py`](file:///e:/NeuroOS/src/neuroos/lab/auth.py), [`store.py`](file:///e:/NeuroOS/src/neuroos/projects/store.py)

## Organization & Role Model

- **7 Roles (`LabRole`):** `org_admin`, `pi`, `researcher`, `student`, `collaborator`, `reviewer`, `guest`.
- **Organization Isolation:** `LabAuthManager.require_permission(user_id, org_id, permission)` blocks cross-organization access (`PermissionError` logged to `auth_audit_log`).
- **Project Persistence:** `ProjectStore` (`projects.db`) persists research projects, experiments, presets, and anatomical annotations across BioLab, NeuroTwin, NeuroAI, ComparativeLab, and ComputeLab.
