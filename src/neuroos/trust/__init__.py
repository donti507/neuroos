"""neuroos.trust: Reconstruction-aware uncertainty, distances, and slow-subspace drift theory."""

from neuroos.trust.distances import (
    angular_maps,
    depth_matched_distance,
    infer_compass_positions,
    map_distance,
    type_shares,
    wiring_map_distance,
)
from neuroos.trust.early_warning import (
    compute_p3_features,
    early_warning_label,
    load_frozen_x2b_model,
    score_from_features,
    score_p3_bump_loss,
)
from neuroos.trust.exploratory_extensions import (
    m1_finite_time_growth,
    m5_mode_resolved_drift,
    non_normal_diagnostics,
    perturbation_specificity_control,
    reproduce_exploratory_aucs,
    trajectory_dependent_jacobian,
)
from neuroos.trust.slow_subspace import (
    jacobian_spectrum,
    predict_slow_subspace_drift,
    slow_projection,
    slow_projection_checked,
    weight_scale_fragility,
)

__all__ = [
    "angular_maps",
    "compute_p3_features",
    "depth_matched_distance",
    "early_warning_label",
    "infer_compass_positions",
    "jacobian_spectrum",
    "load_frozen_x2b_model",
    "m1_finite_time_growth",
    "m5_mode_resolved_drift",
    "map_distance",
    "non_normal_diagnostics",
    "perturbation_specificity_control",
    "predict_slow_subspace_drift",
    "reproduce_exploratory_aucs",
    "score_from_features",
    "score_p3_bump_loss",
    "slow_projection",
    "slow_projection_checked",
    "trajectory_dependent_jacobian",
    "type_shares",
    "weight_scale_fragility",
    "wiring_map_distance",
]
