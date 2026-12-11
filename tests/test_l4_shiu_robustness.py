"""Fast CI tests for scripts/l4_shiu_robustness.py and empirical curve outside-bin keeping."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from neuroos.core.circuit import CircuitData
from neuroos.perturb import weight_dependent_dropout


def test_empirical_dropout_keeps_edges_outside_bins() -> None:
    # 20 edges of weight=2.0 (in 1-2 bin where survival_fraction is None) + 20 edges of weight=8.0
    ids = [f"n{i}" for i in range(21)]
    rows = [{"pre": ids[i], "post": ids[i + 1], "weight": 2.0} for i in range(20)] + [
        {"pre": ids[i + 1], "post": ids[i], "weight": 8.0} for i in range(20)
    ]
    c = CircuitData(
        edges=pd.DataFrame(rows),
        neurons=pd.DataFrame({"id": ids, "type": ["T"] * 21, "instance": ids}),
        name="outside_test",
    )
    curve = {
        "circuit_a": "a",
        "circuit_b": "b",
        "overall_survival": 0.1,
        "bins": [
            {"w_min": 1.0, "w_max": 2.0, "survival_fraction": None},
            {"w_min": 3.0, "w_max": 10.0, "survival_fraction": 0.5},
        ],
    }
    pert, prov = weight_dependent_dropout(c, seed=0, preset="empirical", curve=curve)
    assert prov.parameters["edges_outside_curve_bins"] == 20
    # All 20 edges of weight=2.0 must be kept, never dropped
    assert int((pert.edges["weight"] == 2.0).sum()) == 20


def test_l4_shiu_robustness_dry_run_and_paired_baselines(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    script = repo_root / "scripts" / "l4_shiu_robustness.py"
    out_dir = tmp_path / "l4_out"

    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root / "src")
    proc = subprocess.run(
        [sys.executable, "-O", str(script), "--dry-run", "--out", str(out_dir)],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    assert "Single-trial time:" in proc.stdout
    assert "Estimated total runtime" in proc.stdout

    rep_json = out_dir / "report.json"
    rep_html = out_dir / "report.html"
    assert rep_json.exists()
    assert rep_html.exists()
    html_text = rep_html.read_text(encoding="utf-8")
    assert "mixes biological variability and reconstruction error" in html_text

    rep = json.loads(rep_json.read_text(encoding="utf-8"))
    assert rep["status"] == "EXPERIMENTAL"
    assert rep["dry_run"] is True
    assert rep["margin_hz"] == 2.2
    assert rep["r_poi_hz"] == 200.0

    expected_conditions = {
        "cross_individual_dropout",
        "transmitter_sign_flip",
        "asymmetric_input_loss",
        "combined",
    }
    assert set(rep["conditions"].keys()) == expected_conditions
    for cond in expected_conditions:
        c = rep["conditions"][cond]
        assert c["status"] == "EXPERIMENTAL"
        assert len(c["mn9_rates_hz"]) == 1
        assert len(c["mn9_baseline_rates_hz"]) == 1
        assert c["mn9_diffs_hz"][0] == pytest.approx(
            c["mn9_rates_hz"][0] - c["mn9_baseline_rates_hz"][0]
        )
        assert len(c["top50_mean_abs_diff_hz"]) == 1
        assert len(c["spearman_vs_baseline"]) == 1
        assert sum(c["top50_verdict_counts"].values()) == len(c["top50_ids"])
        assert c["verdict"]["verdict"] in {"ROBUST", "FRAGILE", "INCONCLUSIVE"}
        assert c["verdict"]["status"] == "EXPERIMENTAL"

    assert rep["conditions"]["cross_individual_dropout"]["edges_outside_curve_bins"] > 0
