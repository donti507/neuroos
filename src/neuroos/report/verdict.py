"""TOST equivalence, minimal-effect testing, Benjamini-Hochberg FDR, and EXPERIMENTAL verdicts."""

from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
from scipy.stats import t as student_t

from neuroos.perturb import DISCLAIMER, load_perturb_params


def benjamini_hochberg(p_values: Sequence[float]) -> list[float]:
    """Compute Benjamini-Hochberg FDR-adjusted q-values."""
    m = len(p_values)
    if m == 0:
        return []
    arr = np.asarray(p_values, dtype=np.float64)
    if np.any(~np.isfinite(arr)) or np.any(arr < 0.0) or np.any(arr > 1.0):
        raise ValueError("All p-values must be finite and in [0, 1]")

    order = np.argsort(arr, kind="mergesort")
    ranked = arr[order]
    ranks = np.arange(1, m + 1, dtype=np.float64)
    raw_q = ranked * (float(m) / ranks)
    adj_sorted = np.minimum.accumulate(raw_q[::-1])[::-1]
    adj_sorted = np.clip(adj_sorted, 0.0, 1.0)

    out = np.empty(m, dtype=np.float64)
    out[order] = adj_sorted
    return [float(v) for v in out]


def estimate_technical_margin(technical_diffs: Sequence[float]) -> float:
    """Estimate output-unit equivalence margin as 95th percentile of |technical output changes|."""
    arr = np.asarray(technical_diffs, dtype=np.float64)
    if arr.ndim != 1 or arr.size < 2:
        raise ValueError("technical_diffs must be a 1-D sequence with at least 2 observations")
    if not np.all(np.isfinite(arr)):
        raise ValueError("technical_diffs contains non-finite values")
    pct = float(load_perturb_params()["verdict"]["technical_margin_percentile"])
    margin = float(np.percentile(np.abs(arr), pct))
    if margin <= 0.0:
        raise ValueError("Estimated technical margin is <= 0; provide an explicit positive margin")
    return margin


def tost_equivalence_test(
    diffs: Sequence[float],
    *,
    margin: float | None = None,
    technical_diffs: Sequence[float] | None = None,
    alpha: float | None = None,
) -> dict[str, Any]:
    """Run TOST equivalence (|mu| < margin) and one-sided minimal-effect test (|mu| > margin)."""
    params = load_perturb_params()
    if margin is not None:
        delta = float(margin)
        margin_source = "user"
        technical_n: int | None = None
    elif technical_diffs is not None:
        delta = estimate_technical_margin(technical_diffs)
        margin_source = "technical_p95"
        technical_n = int(len(technical_diffs))
    else:
        raise ValueError(
            "Output-unit margin is required: provide explicit margin or technical_diffs "
            "(never reuse weight-noise 0.30 as an output margin)."
        )

    if not math.isfinite(delta) or delta <= 0.0:
        raise ValueError(f"Equivalence margin must be finite and > 0, got {delta!r}")

    sig_alpha = float(params["verdict"]["default_alpha"]) if alpha is None else float(alpha)
    if not math.isfinite(sig_alpha) or sig_alpha <= 0.0 or sig_alpha >= 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {sig_alpha!r}")

    x = np.asarray(diffs, dtype=np.float64)
    if x.ndim != 1 or x.size < 2:
        raise ValueError("diffs must be a 1-D sequence with at least 2 observations")
    if not np.all(np.isfinite(x)):
        raise ValueError("diffs contains non-finite values")

    n = int(x.size)
    mean_diff = float(np.mean(x))
    sd_diff = float(np.std(x, ddof=1))

    if sd_diff == 0.0:
        p_tost = 0.0 if abs(mean_diff) < delta else 1.0
        p_met = 0.0 if abs(mean_diff) > delta else 1.0
        p_diff = 1.0 if mean_diff == 0.0 else 0.0
        effect_size = 0.0 if mean_diff == 0.0 else math.copysign(math.inf, mean_diff)
    else:
        se = sd_diff / math.sqrt(float(n))
        df = n - 1
        # TOST for H0_equiv: |mu| >= delta
        t1 = (mean_diff - (-delta)) / se
        t2 = (mean_diff - delta) / se
        p1 = float(student_t.sf(t1, df))
        p2 = float(student_t.cdf(t2, df))
        p_tost = max(p1, p2)

        # Minimal-effect test for H0_met: |mu| <= delta vs H1_met: |mu| > delta (two-sided correction)
        p_upper = float(student_t.sf((mean_diff - delta) / se, df))
        p_lower = float(student_t.cdf((mean_diff + delta) / se, df))
        p_met = min(1.0, 2.0 * min(p_upper, p_lower))

        # Two-sided difference test vs 0 (informational)
        t_diff = abs(mean_diff) / se
        p_diff = float(2.0 * student_t.sf(t_diff, df))
        effect_size = mean_diff / sd_diff

    return {
        "n": n,
        "mean_diff": mean_diff,
        "sd_diff": sd_diff,
        "margin": delta,
        "margin_source": margin_source,
        "technical_n": technical_n,
        "alpha": sig_alpha,
        "p_tost": float(np.clip(p_tost, 0.0, 1.0)),
        "p_minimal_effect": float(np.clip(p_met, 0.0, 1.0)),
        "p_diff": float(np.clip(p_diff, 0.0, 1.0)),
        "effect_size_d": float(effect_size),
    }


def robustness_verdict(
    outputs: dict[str, Sequence[float]],
    *,
    null_scores: dict[str, Sequence[float]] | None = None,
    margin: float | None = None,
    technical_outputs: dict[str, Sequence[float]] | None = None,
    alpha: float | None = None,
) -> dict[str, Any]:
    """Compute BH-corrected TOST + minimal-effect robustness verdict (ROBUST / FRAGILE / INCONCLUSIVE)."""
    if not outputs:
        raise ValueError("outputs must contain at least one metric")

    params = load_perturb_params()
    verdict_citation = str(params["verdict"]["citation"])
    sig_alpha = float(params["verdict"]["default_alpha"]) if alpha is None else float(alpha)

    names = sorted(outputs.keys())
    raw_tests: dict[str, dict[str, Any]] = {}
    for name in names:
        tech_diffs = technical_outputs.get(name) if technical_outputs is not None else None
        raw_tests[name] = tost_equivalence_test(
            outputs[name],
            margin=margin,
            technical_diffs=tech_diffs,
            alpha=sig_alpha,
        )

    q_tost_list = benjamini_hochberg([raw_tests[n]["p_tost"] for n in names])
    q_met_list = benjamini_hochberg([raw_tests[n]["p_minimal_effect"] for n in names])
    q_diff_list = benjamini_hochberg([raw_tests[n]["p_diff"] for n in names])

    per_output: dict[str, dict[str, Any]] = {}
    for name, qt, qm, qd in zip(names, q_tost_list, q_met_list, q_diff_list):
        t_res = raw_tests[name]
        if qt <= sig_alpha:
            label = "ROBUST"
        elif qm <= sig_alpha:
            label = "FRAGILE"
        else:
            label = "INCONCLUSIVE"

        null_mean: float | None = None
        if null_scores is not None and name in null_scores:
            null_arr = np.asarray(null_scores[name], dtype=np.float64)
            if null_arr.size > 0:
                null_mean = float(np.mean(null_arr))

        per_output[name] = {
            **t_res,
            "q_tost": qt,
            "q_minimal_effect": qm,
            "q_diff": qd,
            "null_mean": null_mean,
            "verdict": label,
            "status": "EXPERIMENTAL",
        }

    labels = [per_output[n]["verdict"] for n in names]
    if "FRAGILE" in labels:
        overall = "FRAGILE"
    elif all(lbl == "ROBUST" for lbl in labels):
        overall = "ROBUST"
    else:
        overall = "INCONCLUSIVE"

    margin_sources = sorted({per_output[n]["margin_source"] for n in names})
    return {
        "verdict": overall,
        "status": "EXPERIMENTAL",
        "citation": verdict_citation,
        "disclaimer": DISCLAIMER,
        "margin_sources": margin_sources,
        "alpha": sig_alpha,
        "outputs": per_output,
    }
