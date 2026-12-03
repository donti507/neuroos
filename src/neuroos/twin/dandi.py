"""DANDI 000289 integration: real EPG phase, amplitude, FWHM width, and MSD drift extraction."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from neuroos.core.contracts import EpistemicStatus
from neuroos.twin.simulator import fit_msd_diffusion


def pb_angles(n_rois: int) -> np.ndarray:
    """Basnak et al. (2025) protocerebral-bridge ROI angular mapping."""
    if n_rois < 2:
        raise ValueError(f"n_rois must be >= 2, got {n_rois}")
    d = np.arange(n_rois, dtype=np.float64)
    return np.mod(d / d.max() * 2.0 * np.pi * (15.0 / 8.0), 2.0 * np.pi)


def extract_epg_bump_metrics(
    dff: np.ndarray,
    dt_s: float,
    max_lag_s: float = 3.0,
) -> dict[str, Any]:
    """Extract per-frame EPG phase, population-vector amplitude, periodic FWHM width, and MSD drift.

    Operates strictly on real or caller-supplied fluorescence arrays (never fabricates data).
    """
    dff = np.asarray(dff, dtype=np.float64)
    if dff.ndim != 2 or dff.shape[1] < 4:
        raise ValueError("dff must be a 2D array (frames x rois) with at least 4 ROIs")

    th = pb_angles(dff.shape[1])
    x = np.clip(dff, 0.0, None)
    raw_sum = x.sum(axis=1)
    valid_frame = np.isfinite(raw_sum) & (raw_sum > 0.0)
    z = np.where(
        valid_frame,
        (x * np.exp(1j * th)).sum(axis=1) / np.where(valid_frame, raw_sum, 1.0),
        np.nan + 0j,
    )
    phase = np.where(valid_frame, np.angle(z), np.nan)
    amplitude = np.where(valid_frame, np.abs(z), np.nan)
    peak_dff = np.max(x, axis=1)

    # Periodic FWHM per frame along sorted ROI angles
    order = np.argsort(th)
    n_rois = len(th)
    widths_deg = np.full(len(x), np.nan, dtype=np.float64)
    for t in range(len(x)):
        prof = x[t, order]
        pk = float(prof.max())
        if pk <= 0:
            continue
        half = 0.5 * pk
        pk_idx = int(np.argmax(prof))

        def _cross(direction: int) -> float:
            for step in range(1, n_rois + 1):
                prev_v = prof[(pk_idx + direction * (step - 1)) % n_rois]
                next_v = prof[(pk_idx + direction * step) % n_rois]
                if next_v < half:
                    frac = (prev_v - half) / max(prev_v - next_v, 1e-12)
                    return (step - 1) + frac
            return n_rois / 2.0

        widths_deg[t] = min(360.0, (_cross(1) + _cross(-1)) * 360.0 / n_rois)

    # Unwrap phase per contiguous finite segment so NaN frames do not poison subsequent frames
    bouts: list[np.ndarray] = []
    idx = 0
    n_t = len(phase)
    while idx < n_t:
        if not np.isfinite(phase[idx]):
            idx += 1
            continue
        end = idx
        while end < n_t and np.isfinite(phase[end]):
            end += 1
        if end - idx >= 2:
            bouts.append(np.unwrap(phase[idx:end]))
        idx = end
    if not bouts:
        raise ValueError("No valid contiguous fluorescence frames for MSD diffusion fit")
    d_est, sigma_est = fit_msd_diffusion(bouts, dt_s=dt_s, max_lag_s=max_lag_s, wrapped=False)
    return {
        "phase_rad": phase,
        "amplitude_pva": amplitude,
        "peak_dff": peak_dff,
        "fwhm_deg": widths_deg,
        "diffusion_D_rad2_s": d_est,
        "jitter_sigma_rad": sigma_est,
        "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
    }


def load_dandi_000289_reference_tables(references_dir: str | Path) -> dict[str, Any]:
    """Load archived DANDI 000289 session metadata and per-fly darkness/bright-cue drift."""
    fly_dir = Path(references_dir) / "chessfly" / "new_study" / "results" / "fly_data"
    res_dir = Path(references_dir) / "chessfly" / "new_study" / "results"
    trials_path = fly_dir / "dandi_trials.csv"
    per_fly_path = fly_dir / "drift_per_fly.csv"
    summary_path = res_dir / "drift_final_numbers.csv"
    for p in (trials_path, per_fly_path, summary_path):
        if not p.exists():
            raise FileNotFoundError(f"Missing DANDI 000289 reference file: {p}")

    return {
        "trials": pd.read_csv(trials_path),
        "per_fly_D": pd.read_csv(per_fly_path),
        "summary": pd.read_csv(summary_path),
        "epistemic_tag": EpistemicStatus.ESTABLISHED_V2.value,
    }
