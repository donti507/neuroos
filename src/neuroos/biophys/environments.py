"""Track H: Extensible closed-loop virtual sensory environment (simplified compass navigation)."""

from __future__ import annotations

from typing import Any

import numpy as np


def run_closed_loop_environment(
    *,
    n_steps: int = 80,
    angular_velocity_deg_per_step: float = 3.0,
    sensory_noise_deg: float = 2.0,
    feedback_gain: float = 0.85,
    seed: int = 0,
) -> dict[str, Any]:
    """Closed-loop heading tracking with moving landmark, angular velocity input, and feedback."""
    rng = np.random.default_rng(seed)
    true_heading = np.zeros(n_steps, dtype=np.float64)
    decoded_heading = np.zeros(n_steps, dtype=np.float64)
    landmark_cue = np.zeros(n_steps, dtype=np.float64)

    for t in range(1, n_steps):
        true_heading[t] = (true_heading[t - 1] + angular_velocity_deg_per_step) % 360.0
        landmark_cue[t] = (true_heading[t] + rng.normal(0.0, sensory_noise_deg)) % 360.0
        # Circular error & simplified closed-loop update
        err = ((landmark_cue[t] - decoded_heading[t - 1] + 180.0) % 360.0) - 180.0
        decoded_heading[t] = (decoded_heading[t - 1] + feedback_gain * err) % 360.0

    abs_err = np.abs(((decoded_heading - true_heading + 180.0) % 360.0) - 180.0)
    return {
        "environment": "VirtualCompassLandmarkEnv",
        "n_steps": n_steps,
        "mean_tracking_error_deg": round(float(np.mean(abs_err)), 4),
        "final_tracking_error_deg": round(float(abs_err[-1]), 4),
        "true_heading_deg": np.round(true_heading, 2).tolist(),
        "decoded_heading_deg": np.round(decoded_heading, 2).tolist(),
        "landmark_cue_deg": np.round(landmark_cue, 2).tolist(),
        "embodiment_disclaimer": (
            "Simplified closed-loop heading interface (ready for future FlyGym adapter); "
            "does NOT implement full biomechanical or motor embodiment."
        ),
    }
