"""Checks for scripts/summarize_l4_results.py (independent recomputation, no self-comparison)."""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("summarize_l4_results", ROOT / "scripts" / "summarize_l4_results.py")
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


def test_mean_sd_matches_closed_form():
    xs = [2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
    m, sd = mod.mean_sd(xs)
    hand_mean = sum(xs) / len(xs)
    hand_sd = math.sqrt(sum((x - hand_mean) ** 2 for x in xs) / (len(xs) - 1))
    assert m == 5.0 == hand_mean
    assert math.isclose(sd, hand_sd)


def test_report_checksums_match():
    sums = (ROOT / "results" / "l4_shiu" / "SHA256SUMS.txt").read_text().split("\n")
    import hashlib

    for line in filter(None, sums):
        digest, rel = line.split(maxsplit=1)
        assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == digest


def test_replication_mean_recomputed_independently():
    rep = json.loads((ROOT / "results" / "l4_shiu" / mod.RUNS["replication"] / "report.json").read_text())
    for n in rep["nt_scan"]["neurons"]:
        diffs = [f - b for f, b in zip(n["mn9_flipped_rates_hz"], n["mn9_baseline_rates_hz"])]
        assert math.isclose(sum(diffs) / len(diffs), n["mn9_diff_hz"], abs_tol=1e-9)


def test_doc_is_up_to_date():
    assert (ROOT / "docs" / "L4_RESULTS.md").read_text(encoding="utf-8") == mod.build()
