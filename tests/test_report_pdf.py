"""Tests for citable PDF generation (neuroos report --pdf and neuroos compare --pdf)."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pandas as pd
import pytest

from neuroos.cli import main as cli_main


def _extract_pdf_text_lines(pdf_bytes: bytes) -> list[str]:
    text = pdf_bytes.decode("ascii", errors="replace")
    raw_matches = re.findall(r"\(([^()]*(?:\\.[^()]*)*)\)\s*Tj", text)
    lines: list[str] = []
    for item in raw_matches:
        unescaped = item.replace("\\(", "(").replace("\\)", ")").replace("\\\\", "\\")
        lines.append(unescaped)
    return lines


def _extract_kv_numbers(lines: list[str]) -> dict[str, float]:
    out: dict[str, float] = {}
    for line in lines:
        for part in line.split("|"):
            m = re.match(r"^\s*([a-zA-Z0-9_]+)\s*=\s*([-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)\s*$", part)
            if m:
                out[m.group(1)] = float(m.group(2))
    return out


def test_neuroos_report_pdf_matches_report_json(tmp_path: Path) -> None:
    out_dir = tmp_path / "out_pdf"
    rc = cli_main(
        [
            "report",
            "--source",
            "mcns|neuron|0|0.0",
            "--target",
            "fafb",
            "--scale",
            "0.02",
            "--out",
            str(out_dir),
            "--pdf",
        ]
    )
    assert rc == 0
    pdf_path = out_dir / "report.pdf"
    assert (out_dir / "report.html").exists()
    assert pdf_path.exists()

    pdf_bytes = pdf_path.read_bytes()
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert pdf_bytes.rstrip().endswith(b"%%EOF")

    lines = _extract_pdf_text_lines(pdf_bytes)
    joined = "\n".join(lines)
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))

    # Required citable provenance fields
    assert "10.5281/zenodo.24989279" in joined
    assert report["commit_hash"] in joined
    assert "NeuroOS version:" in joined
    assert re.search(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", joined)
    assert re.search(r"[0-9a-f]{64}", joined)

    # Every number in the PDF equals report.json
    kv = _extract_kv_numbers(lines)
    secs = report["sections"]
    s1 = secs["wiring_difference"]
    s2 = secs["drift_prediction"]
    s3 = secs["bump_loss_early_warning"]
    s4 = secs["failure_type_simulation"]

    expected = {
        "raw_thinned_mean": s1["raw_thinned_mean"],
        "noise_floor_mean": s1["noise_floor_mean"],
        "excess_mean": s1["excess_mean"],
        "depth": s1["depth"],
        "threshold": s1["threshold"],
        "reps": s1["reps"],
        "median_abs_change_rad": s2["median_abs_change_rad"],
        "max_abs_change_rad": s2["max_abs_change_rad"],
        "valid_fraction": s2["valid_fraction"],
        "median_prob_any_loss": s3["median_prob_any_loss"],
        "fraction_gt_0_5": s3["fraction_gt_0_5"],
        "horizon": s4["horizon"],
        "n_starts": s4["n_starts"],
        "intact": s4["counts"]["intact"],
        "drift": s4["counts"]["drift"],
        "collapse": s4["counts"]["collapse"],
        "runaway": s4["counts"]["runaway"],
        "baseline_lost_count": s4["baseline_lost_count"],
    }
    for key, exp_val in expected.items():
        assert key in kv, f"Missing {key} in PDF"
        assert kv[key] == pytest.approx(float(exp_val), rel=0.0, abs=0.0)


def test_neuroos_compare_pdf_matches_report_json_and_sha256(tmp_path: Path) -> None:
    a_csv = tmp_path / "a.csv"
    b_csv = tmp_path / "b.csv"
    out_dir = tmp_path / "cmp_out"
    pd.DataFrame({"pre": ["n1", "n2"], "post": ["n2", "n3"], "weight": [3.0, 4.0]}).to_csv(a_csv, index=False)
    pd.DataFrame({"pre": ["n1", "n3"], "post": ["n2", "n1"], "weight": [3.0, 5.0]}).to_csv(b_csv, index=False)

    rc = cli_main(["compare", "--a", str(a_csv), "--b", str(b_csv), "--out", str(out_dir), "--pdf"])
    assert rc == 0

    pdf_bytes = (out_dir / "report.pdf").read_bytes()
    assert pdf_bytes.startswith(b"%PDF-1.4")
    lines = _extract_pdf_text_lines(pdf_bytes)
    joined = "\n".join(lines)
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))

    sha_a = hashlib.sha256(a_csv.read_bytes()).hexdigest()
    sha_b = hashlib.sha256(b_csv.read_bytes()).hexdigest()
    assert sha_a in joined
    assert sha_b in joined
    assert "10.5281/zenodo.24989279" in joined

    kv = _extract_kv_numbers(lines)
    wd = report["wiring_difference"]
    for key in (
        "matched_count",
        "unmatched_a_count",
        "unmatched_b_count",
        "weight_correlation",
        "edge_jaccard",
        "normalized_frobenius_diff",
    ):
        assert kv[key] == pytest.approx(float(wd[key]), rel=0.0, abs=0.0)
