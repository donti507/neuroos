"""neuroos.experiment: Dependence-aware statistics and information-gain experimental design."""

from neuroos.experiment.design import (
    design_next_experiment,
    exact_animal_label_permutation,
    exact_fly_sign_flip,
    exact_unordered_pair_permutation,
    expected_information_gain,
    gaussian_linear_eig,
    hierarchical_fly_eig,
    nested_mc_gaussian_eig,
    tost_equivalence_ci,
)

__all__ = [
    "design_next_experiment",
    "exact_animal_label_permutation",
    "exact_fly_sign_flip",
    "exact_unordered_pair_permutation",
    "expected_information_gain",
    "gaussian_linear_eig",
    "hierarchical_fly_eig",
    "nested_mc_gaussian_eig",
    "tost_equivalence_ci",
]
