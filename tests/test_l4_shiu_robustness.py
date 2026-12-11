"""Fast CI test for scripts/l4_shiu_robustness.py (--dry-run)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def test_l4_shiu_robustness_dry_run(tmp_path: Path) -> None:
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
    assert "Estimated runtime:" in proc.stdout

    rep_json = out_dir / "report.json"
    rep_html = out_dir / "report.html"
    assert rep_json.exists()
    assert rep_html.exists()

    rep = json.loads(rep_json.read_text(encoding="utf-8"))
    assert rep["status"] == "EXPERIMENTAL"
    assert rep["dry_run"] is True
    assert rep["margin_hz"] == 2.2
    assert rep["r_poi_hz"] == 200.0

    expected_conditions = {
        "weight_dependent_dropout",
        "transmitter_sign_flip",
        "asymmetric_input_loss",
        "combined",
    }
    assert set(rep["conditions"].keys()) == expected_conditions
    for cond in expected_conditions:
        c = rep["conditions"][cond]
        assert c["status"] == "EXPERIMENTAL"
        assert len(c["mn9_rates_hz"]) == 1
        assert 1 <= len(c["top50_ids"]) <= 50
        assert c["verdict"]["verdict"] in {"ROBUST", "FRAGILE", "INCONCLUSIVE"}
        assert c["verdict"]["status"] == "EXPERIMENTAL"
