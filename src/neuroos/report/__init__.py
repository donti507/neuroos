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

__all__ = [
    "DEMO_CASES",
    "DISCLAIMER",
    "SCHEMA_PATH",
    "compare_circuits",
    "compute_wiring_difference",
    "export_demo",
    "render_compare_html",
    "render_report_html",
    "robustness_report",
    "validate_report_schema",
]
