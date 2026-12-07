"""Paper-number parity tests reading and recomputing directly from exact ChessFly v3 result files."""

from __future__ import annotations

import itertools
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import pearsonr


def _require_v3_file(references_dir: Path, filename: str) -> Path:
    path = references_dir / "chessfly" / "new_study" / "results_v3" / filename
    if not path.is_file():
        raise FileNotFoundError(f"Required ChessFly v3 result file missing: {path}")
    return path


def test_paper_h1_r_and_slope_from_confirm_h1_h3(references_dir: Path) -> None:
    """H1 (s=0.02, 104 units): recompute median_r (0.842) and median_slope (0.892) from confirm_h1_h3.csv & summary."""
    csv_path = _require_v3_file(references_dir, "confirm_h1_h3.csv")
    summary_path = _require_v3_file(references_dir, "confirm_h1_h3_summary.txt")

    df = pd.read_csv(csv_path)
    sub = df[(df["scale"] == 0.02) & (~df["control_lost200"]) & (~df["bump_lost200"]) & (~df["diverged"])]
    rs: list[float] = []
    slopes: list[float] = []
    for _, grp in sub.groupby(["network", "target"]):
        if len(grp) >= 10:
            rs.append(float(pearsonr(grp["predicted_change200"], grp["observed_change200"])[0]))
            slopes.append(float(np.polyfit(grp["predicted_change200"], grp["observed_change200"], 1)[0]))
    if len(rs) != 104:
        raise RuntimeError(f"Expected 104 H1 units at s=0.02, got {len(rs)}")

    med_r = float(np.median(rs))
    med_slope = float(np.median(slopes))

    summary_text = summary_path.read_text(encoding="utf-8")
    if "0.842472" not in summary_text or "0.892096" not in summary_text:
        raise RuntimeError("confirm_h1_h3_summary.txt missing expected pooled s=0.02 primary H1 row")
    if abs(med_r - 0.842472) > 1e-5:
        raise RuntimeError(f"Recomputed H1 median_r {med_r} != confirm_h1_h3_summary.txt (0.842472)")
    if abs(med_slope - 0.892096) > 1e-5:
        raise RuntimeError(f"Recomputed H1 median_slope {med_slope} != confirm_h1_h3_summary.txt (0.892096)")


def test_paper_p3_auc_from_p3_h1_and_summary(references_dir: Path) -> None:
    """P3: verify pooled AUC (0.765) from results_v3/p3_H1.csv (column `auc`) and p3_summary.txt."""
    p3_csv = _require_v3_file(references_dir, "p3_H1.csv")
    p3_summary = _require_v3_file(references_dir, "p3_summary.txt")

    df = pd.read_csv(p3_csv)
    pooled = df[(df["hypothesis"] == "P3-H1") & (df["set"] == "pooled") & (df["outcome"] == "any_loss") & (df["score"] == "prob_any_loss")]
    if len(pooled) != 1:
        raise RuntimeError(f"Expected 1 pooled P3-H1 row in {p3_csv}, got {len(pooled)}")
    auc_val = float(pooled["auc"].iloc[0])
    if abs(auc_val - 0.765) > 1e-3:
        raise RuntimeError(f"P3-H1 pooled auc {auc_val} != 0.765 +/- 1e-3")

    summary_txt = p3_summary.read_text(encoding="utf-8")
    if "CONFIRMATORY P3" not in summary_txt:
        raise RuntimeError(f"Unexpected header in {p3_summary}")


def test_paper_hb1_median_d_and_sign_flip_p_from_addb_hb1(references_dir: Path) -> None:
    """HB1: recompute median d (0.759 deg) and exact one-sided sign-flip p (0.3779) from results_v3/addB_HB1.csv."""
    hb1_csv = _require_v3_file(references_dir, "addB_HB1.csv")
    df = pd.read_csv(hb1_csv)

    unordered = df[df["row_type"] == "unordered_pair"]
    if len(unordered) != 10:
        raise RuntimeError(f"Expected 10 unordered_pair rows in {hb1_csv}, got {len(unordered)}")
    d_vals = unordered["d_deg"].to_numpy(dtype=np.float64)

    med_d = float(np.median(d_vals))
    obs_mean = float(np.mean(d_vals))
    signs = np.array(list(itertools.product([-1.0, 1.0], repeat=len(d_vals))), dtype=np.float64)
    perm_means = (signs @ d_vals) / float(len(d_vals))
    p_exact = float(np.mean(perm_means >= obs_mean - 1e-12))

    test_row = df[df["row_type"] == "test"].iloc[0]
    if abs(med_d - float(test_row["median_d_deg"])) > 1e-6 or abs(med_d - 0.759) > 1e-3:
        raise RuntimeError(f"HB1 median d mismatch: {med_d} vs archived {test_row['median_d_deg']}")
    if abs(p_exact - float(test_row["p_one_sided"])) > 1e-6 or abs(p_exact - 0.3779) > 1e-4:
        raise RuntimeError(f"HB1 exact sign-flip p mismatch: {p_exact} vs archived {test_row['p_one_sided']}")


def test_paper_fixa_detector_ratio_from_x4_stats(references_dir: Path) -> None:
    """Fix A (63.4%): verify and recompute from results_v3/x4_stats.csv and x4_summary.txt."""
    x4_csv = _require_v3_file(references_dir, "x4_stats.csv")
    x4_summary = _require_v3_file(references_dir, "x4_summary.txt")

    df = pd.read_csv(x4_csv)
    row = df[
        (df["question"] == "Fix A")
        & (df["metric"] == "detector_to_min_between_fly_excess")
        & (df["comparison"] == "fafb / fafb_buhmann")
        & (df["reference_pair"] == "hemibrain / fafb")
    ]
    if len(row) != 1:
        raise RuntimeError(f"Expected 1 Fix A row for fafb / fafb_buhmann in {x4_csv}, got {len(row)}")
    est = float(row["estimate"].iloc[0])
    recomp = float(row["numerator"].iloc[0]) / float(row["denominator"].iloc[0])
    if abs(recomp - est) > 1e-9:
        raise RuntimeError(f"Fix A numerator/denominator {recomp} != estimate {est}")
    if abs(est * 100.0 - 63.4) > 0.1:
        raise RuntimeError(f"Fix A percentage {est * 100.0:.4f}% != 63.4% +/- 0.1%")

    summary_txt = x4_summary.read_text(encoding="utf-8")
    if "0.634159" not in summary_txt:
        raise RuntimeError(f"x4_summary.txt missing expected 0.634159 Fix A entry")
