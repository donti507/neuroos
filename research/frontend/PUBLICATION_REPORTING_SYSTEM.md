# Publication Reporting System — NeuroReport (Phase 5K Track J)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`ecosystem.py`](file:///e:/NeuroOS/src/neuroos/lab/ecosystem.py) (`ReportGenerator`)

## Traceable Multi-Format Exports

`ReportGenerator.generate` produces **Markdown**, **LaTeX**, **HTML**, and **BibTeX** strictly from stored `protocol`, `baseline_metrics`, `intervention_metrics`, and `reliability` records, separating **Observations (Computed)**, **Deductions & Reliability Audit**, and **Limitations** without fabricating metrics or citations.
