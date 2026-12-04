# Phase 6 Release Blocker Registry (Phase 5K Track T)

**Epistemic Status:** `V3_AUDIT` / `EXPLORATORY`

| Blocker | Severity | Scientific / Product Impact | Current Status | Required Remediation |
| --- | --- | --- | --- | --- |
| Phase 3 H2/H3 Preregistration v2 failures & `K=4` fly sample limit | **High** | Limits statistical power & prevents whole-brain claims | Preserved (`V3_AUDIT`) | Independent biological experiments ($K \ge 8$ animals) |
| External *C. elegans*, Zebrafish, Mouse, Human raw data uncached | **High** | Non-Drosophila adapters raise `FileNotFoundError` | Blocked by external data | Cache verified OpenWorm/ZBB/MICrONS/H01 files |
| Experimental biophysical model calibration (BioLab / MultiSpecies) | **High** | Simulations remain `EXPLORATORY_BIOLOGICAL_MODEL` | Unvalidated | Fit against patch-clamp / NWB recordings |
| Docker Desktop proxy CA (`auth.docker.io` `x509`) | **Medium** | Containerized builds blocked on this host | Blocked by infrastructure | Install authorized proxy CA into Docker Desktop VM |
| Remote SLURM HPC & Cloud worker execution | **Medium** | External cluster/cloud execution unverified | Externally unverified | Run authorized test jobs on target cluster |
| Independent external security audit & PostgreSQL testing | **Medium** | Internal tests only; SQLite single-node | Internal only | External pentest + live PostgreSQL CI |
