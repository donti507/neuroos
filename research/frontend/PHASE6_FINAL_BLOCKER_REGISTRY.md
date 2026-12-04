# Phase 6 Final Blocker Registry (Phase 5L)

| Blocker | Severity | Status | Required Action |
| --- | --- | --- | --- |
| Phase 3 H2/H3 failures & `K=4` fly sample limit | High | `PRESERVED` | Independent biological experiments ($K \ge 8$) |
| External *C. elegans*/Zebrafish/Mouse/Human raw files | High | `BLOCKED_BY_EXTERNAL_DEPENDENCY` | Cache OpenWorm/ZBB/MICrONS/H01 offline or on trusted network |
| Experimental biophysical parameter calibration | High | `UNVALIDATED` | Fit against patch-clamp / NWB recordings |
| Docker Desktop proxy CA (`auth.docker.io` `x509`) | Medium | `BLOCKED_BY_EXTERNAL_DEPENDENCY` | Install authorized proxy CA in Docker Desktop VM |
| Remote SLURM, Cloud & PostgreSQL external runs | Medium | `EXTERNALLY_UNVERIFIED` | Provision authorized cluster/DB/IdP credentials |
| Independent security pentest & external reproduction | Medium | `NOT_IMPLEMENTED` | Schedule external audit in Phase 6 |
