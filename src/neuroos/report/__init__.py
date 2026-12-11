"""neuroos.report: Robustness report generation and schema validation."""

from neuroos.report.compare import (
    compare_circuits,
    compute_wiring_difference,
    render_compare_html,
)
from neuroos.report.demo_export import DEMO_CASES, export_demo
from neuroos.report.generator import (
    DISCLAIMER,
    SCHEMA_PATH,
    render_report_html,
    robustness_report,
    validate_report_schema,
)
from neuroos.report.verdict import (
    benjamini_hochberg,
    estimate_technical_margin,
    robustness_verdict,
    tost_equivalence_test,
)

__all__ = [
    "DEMO_CASES",
    "DISCLAIMER",
    "SCHEMA_PATH",
    "benjamini_hochberg",
    "compare_circuits",
    "compute_wiring_difference",
    "estimate_technical_margin",
    "export_demo",
    "render_compare_html",
    "render_report_html",
    "robustness_report",
    "robustness_verdict",
    "tost_equivalence_test",
    "validate_report_schema",
]
