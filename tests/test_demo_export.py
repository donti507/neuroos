"""Tests for neuroos demo-export and parity with neuroos report."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from neuroos.report import export_demo, robustness_report, validate_report_schema


def test_demo_export_case_b_schema_and_report_parity(references_dir: Path, tmp_path: Path) -> None:
    out_dir = tmp_path / "demo_out"
    manifest = export_demo(out_dir, cases=("B",), references_dir=references_dir)

    manifest_path = out_dir / "manifest.json"
    assert manifest_path.exists()
    for key in ("neuroos_version", "git_commit", "chessfly_commit", "cases", "files"):
        assert key in manifest
    assert manifest["chessfly_commit"] == "c33db9f"

    case_dir = out_dir / "B"
    required_files = ("activity.json", "outcomes.json", "diff_edges.json", "report.json")
    for fname in required_files:
        fpath = case_dir / fname
        assert fpath.exists(), f"Missing exported file: {fpath}"
        rel = f"B/{fname}"
        assert rel in manifest["files"]
        assert manifest["files"][rel] == hashlib.sha256(fpath.read_bytes()).hexdigest()

    total_bytes = sum(p.stat().st_size for p in out_dir.rglob("*") if p.is_file())
    assert total_bytes < 10 * 1024 * 1024

    activity = json.loads((case_dir / "activity.json").read_text(encoding="utf-8"))
    for key in ("case", "source_network", "target_version", "scale", "neuron_ids", "ring_angles", "original", "swapped"):
        assert key in activity
    assert len(activity["original"]) == 200
    assert len(activity["swapped"]) == 200
    assert len(activity["original"][0]) == len(activity["neuron_ids"])

    outcomes = json.loads((case_dir / "outcomes.json").read_text(encoding="utf-8"))
    for key in ("bump_angle_original_rad", "bump_angle_swapped_rad", "drift_rad", "bump_loss", "failure_types", "failure_counts"):
        assert key in outcomes
    assert len(outcomes["bump_angle_original_rad"]) == 200
    assert len(outcomes["bump_angle_swapped_rad"]) == 200
    assert len(outcomes["failure_types"]) == 64

    diff_edges = json.loads((case_dir / "diff_edges.json").read_text(encoding="utf-8"))
    for key in ("case", "source_version", "target_version", "columns", "n_changed", "edges"):
        assert key in diff_edges
    assert diff_edges["columns"] == ["pre_id", "post_id", "old_weight", "new_weight"]
    assert diff_edges["n_changed"] == len(diff_edges["edges"]) > 0

    exported_report = json.loads((case_dir / "report.json").read_text(encoding="utf-8"))
    validate_report_schema(exported_report)

    direct_report = robustness_report(
        "mcns|neuron|0|0.0",
        "fafb",
        scale=0.02,
        references_dir=references_dir,
    )
    assert exported_report["sections"]["drift_prediction"] == direct_report["sections"]["drift_prediction"]
    assert exported_report["sections"]["bump_loss_early_warning"] == direct_report["sections"]["bump_loss_early_warning"]


def test_demo_export_cli_help() -> None:
    neuroos_bin = Path(sys.executable).parent / "neuroos"
    proc = subprocess.run([str(neuroos_bin), "demo-export", "--help"], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert "--out" in proc.stdout
