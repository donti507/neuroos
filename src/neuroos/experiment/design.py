"""NeuroExperiment: Dependence-aware statistics (Fix B) and information-gain experimental design."""

from __future__ import annotations

import itertools
from collections.abc import Callable
from typing import Any

import numpy as np
from scipy.stats import rankdata

from neuroos.core.contracts import EpistemicStatus


def _standardized_ranks(arr: np.ndarray) -> np.ndarray:
    """Compute tie-aware average ranks, centered and L2-normalized for exact Spearman correlation."""
    r = rankdata(arr, method="average").astype(np.float64)
    r -= r.mean()
    norm = float(np.linalg.norm(r))
    return r / norm if norm > 0 else r


def exact_unordered_pair_permutation(
    x: np.ndarray,
    y: np.ndarray,
    alternative: str = "greater",
    batch_size: int = 10_000,
) -> dict[str, Any]:
    """Vectorized permutation test for Spearman rho over unordered pairs (preserves ties).

    Explicitly tagged as pair-level conditional sensitivity (not valid standalone animal-level
    inference when pairs share animals).
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if len(x) != len(y):
        raise ValueError("x and y must have identical length")
    if alternative not in {"greater", "less"}:
        raise ValueError("alternative must be 'greater' or 'less'")

    rx = _standardized_ranks(x)
    ry = _standardized_ranks(y)
    obs = float(np.clip(np.dot(rx, ry), -1.0, 1.0))
    n = len(x)

    if n <= 8:
        perm_iter = itertools.permutations(range(n))
        total = 0
        exceed = 0
        while True:
            chunk = list(itertools.islice(perm_iter, batch_size))
            if not chunk:
                break
            idx = np.asarray(chunk, dtype=np.intp)
            rhos = ry[idx] @ rx
            if alternative == "greater":
                exceed += int(np.sum(rhos >= obs - 1e-12))
            else:
                exceed += int(np.sum(rhos <= obs + 1e-12))
            total += len(chunk)
        p_val = exceed / total
        method = "exact_enumeration"
    else:
        rng = np.random.default_rng(0)
        n_perm = 20_000
        exceed = 0
        for start in range(0, n_perm, batch_size):
            b = min(batch_size, n_perm - start)
            idx = np.argsort(rng.random((b, n)), axis=1)
            rhos = ry[idx] @ rx
            if alternative == "greater":
                exceed += int(np.sum(rhos >= obs - 1e-12))
            else:
                exceed += int(np.sum(rhos <= obs + 1e-12))
        p_val = (exceed + 1) / (n_perm + 1)
        method = "monte_carlo_20000"

    return {
        "spearman_rho": obs,
        "p_value": float(p_val),
        "n_pairs": int(n),
        "method": method,
        "inference_scope": "pair_level_conditional_sensitivity",
        "calibration_note": "Valid under pair exchangeability; use exact_animal_label_permutation for animal-level inference.",
        "epistemic_tag": EpistemicStatus.V3_AUDIT.value,
    }


def exact_fly_sign_flip(effects: np.ndarray) -> dict[str, Any]:
    """Exact 2^K sign-flip test over K independent animals (Fix B: K=4 -> min p=0.0625)."""
    effects = np.asarray(effects, dtype=np.float64)
    k = len(effects)
    if k < 1:
        raise ValueError("effects must be non-empty")
    if k > 20:
        raise ValueError(f"Exact 2^K sign-flip enumeration is bounded to K <= 20 (got K={k})")
    obs = float(effects.mean())
    signs = np.array(list(itertools.product((-1.0, 1.0), repeat=k)))
    null_means = (signs * effects[None, :]).mean(axis=1)
    p_one_sided = float((null_means >= obs - 1e-12).mean())
    return {
        "mean_effect": obs,
        "n_animals": int(k),
        "p_one_sided": p_one_sided,
        "min_achievable_p": float(1.0 / (2 ** k)),
        "inference_scope": "animal_level_valid",
        "epistemic_tag": EpistemicStatus.V3_AUDIT.value,
    }


def tost_equivalence_ci(
    diffs: np.ndarray,
    margin: float = 15.0,
    alpha: float = 0.05,
    n_boot: int | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    """90% Student-t CI of the mean and +-margin TOST equivalence check (Fix B).

    Uses exact (1 - 2*alpha) Student-t confidence interval on the mean (default 90% CI for alpha=0.05),
    avoiding the anti-conservative small-n percentile bootstrap of the median.
    `n_boot` and `seed` are accepted for backward API compatibility and ignored.
    """
    _ = (n_boot, seed)
    diffs = np.asarray(diffs, dtype=np.float64)
    if diffs.ndim != 1 or len(diffs) < 3:
        raise ValueError(f"tost_equivalence_ci requires a 1D array with n >= 3, got shape {diffs.shape}")
    if not np.isfinite(diffs).all():
        raise ValueError("tost_equivalence_ci received non-finite values")
    if margin <= 0 or not (0.0 < alpha < 0.5):
        raise ValueError(f"Invalid margin={margin} or alpha={alpha}")

    from scipy.stats import t as student_t

    n = len(diffs)
    mean_diff = float(np.mean(diffs))
    se = float(np.std(diffs, ddof=1) / np.sqrt(n))
    t_crit = float(student_t.ppf(1.0 - alpha, df=n - 1))
    lo = mean_diff - t_crit * se
    hi = mean_diff + t_crit * se
    return {
        "mean_diff": mean_diff,
        "median_diff": float(np.median(diffs)),
        "ci90_low": float(lo),
        "ci90_high": float(hi),
        "margin": float(margin),
        "n": n,
        "method": "tost_t_ci",
        "equivalent": bool(lo > -margin and hi < margin),
        "epistemic_tag": EpistemicStatus.V3_AUDIT.value,
    }


def expected_information_gain(
    hypotheses: list[str],
    experiments: list[str],
    log_likelihood_fn: Callable[[str, str, np.ndarray], float],
    sample_outcome_fn: Callable[[str, str, np.random.Generator], np.ndarray],
    prior: np.ndarray | None = None,
    n_mc: int = 200,
    seed: int = 0,
) -> list[dict[str, Any]]:
    """Rank candidate experiments by expected KL-divergence E_{y|e}[KL(p(H|y,e) || p(H))]."""
    rng = np.random.default_rng(seed)
    n_h = len(hypotheses)
    p_h = np.full(n_h, 1.0 / n_h) if prior is None else np.asarray(prior, dtype=np.float64)
    p_h = p_h / p_h.sum()

    ranked = []
    for exp in experiments:
        rng_exp = np.random.default_rng(seed)
        kls = []
        for _ in range(n_mc):
            h_true = hypotheses[int(rng_exp.choice(n_h, p=p_h))]
            y = sample_outcome_fn(h_true, exp, rng_exp)
            log_likes = np.array([log_likelihood_fn(h, exp, y) for h in hypotheses], dtype=np.float64)
            log_post = np.log(np.maximum(p_h, 1e-30)) + log_likes
            log_post -= np.max(log_post)
            post = np.exp(log_post)
            post /= post.sum()
            kl = float(np.sum(np.where(post > 1e-30, post * np.log(post / np.maximum(p_h, 1e-30)), 0.0)))
            kls.append(kl)
        kls_arr = np.asarray(kls, dtype=np.float64)
        mean_kl = float(np.mean(kls_arr))
        se_kl = float(np.std(kls_arr, ddof=1) / np.sqrt(max(len(kls_arr), 1))) if len(kls_arr) > 1 else 0.0
        ranked.append({
            "experiment": exp,
            "eig_nats": mean_kl,
            "eig_se_nats": se_kl,
            "eig_bits": float(mean_kl / np.log(2.0)),
            "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
        })
    return sorted(ranked, key=lambda r: r["eig_nats"], reverse=True)


def exact_animal_label_permutation(
    pair_values_by_animal_pair: dict[tuple[int, int], float],
    distance_by_animal_pair: dict[tuple[int, int], float],
    n_animals: int = 4,
    alternative: str = "greater",
    alpha: float = 0.05,
    n_family_tests: int = 1,
) -> dict[str, Any]:
    """Exact S_K animal-label permutation over unordered animal pairs (Fix B / SAP-H3).

    For n_animals=4, S_4 induces 24 distinct edge arrangements -> min attainable p = 1/24 = 0.0417.
    Explicitly flags when min_attainable_p >= alpha / n_family_tests (Holm unrejectability).
    """
    if alternative not in {"greater", "less"}:
        raise ValueError(f"alternative must be 'greater' or 'less', got {alternative!r}")
    if n_animals < 2:
        raise ValueError(f"n_animals must be >= 2, got {n_animals}")
    pairs = list(itertools.combinations(range(n_animals), 2))
    missing_y = [p for p in pairs if p not in pair_values_by_animal_pair]
    missing_x = [p for p in pairs if p not in distance_by_animal_pair]
    if missing_y or missing_x:
        raise KeyError(f"Missing animal pairs: values={missing_y}, distances={missing_x}")
    obs_y = np.array([pair_values_by_animal_pair[p] for p in pairs], dtype=np.float64)
    obs_x = np.array([distance_by_animal_pair[p] for p in pairs], dtype=np.float64)
    if not (np.isfinite(obs_y).all() and np.isfinite(obs_x).all()):
        raise ValueError("pair_values_by_animal_pair and distance_by_animal_pair must contain finite values")
    rx = _standardized_ranks(obs_x)
    ry = _standardized_ranks(obs_y)
    obs_rho = float(np.clip(np.dot(rx, ry), -1.0, 1.0))

    pair_to_idx = {p: i for i, p in enumerate(pairs)}
    arrangements = set()
    for perm in itertools.permutations(range(n_animals)):
        arr = tuple(pair_to_idx[tuple(sorted((perm[a], perm[b])))] for a, b in pairs)
        arrangements.add(arr)

    exceed = 0
    for arr in arrangements:
        rho = float(np.clip(np.dot(rx, ry[list(arr)]), -1.0, 1.0))
        if (alternative == "greater" and rho >= obs_rho - 1e-12) or (alternative == "less" and rho <= obs_rho + 1e-12):
            exceed += 1

    p_val = exceed / len(arrangements)
    min_p = 1.0 / len(arrangements)
    holm_thresh = alpha / max(1, n_family_tests)
    return {
        "spearman_rho": obs_rho,
        "p_value": float(p_val),
        "n_animals": int(n_animals),
        "n_distinct_arrangements": len(arrangements),
        "min_attainable_p": float(min_p),
        "holm_threshold": float(holm_thresh),
        "family_can_reject": bool(min_p < holm_thresh),
        "inference_scope": "animal_level_valid",
        "epistemic_tag": EpistemicStatus.V3_AUDIT.value,
    }


def gaussian_linear_eig(n_eff: float, tau: float, sigma: float = 1.0) -> float:
    """Closed-form EIG (nats): 0.5 * ln(1 + n_eff * tau^2 / sigma^2)."""
    return float(0.5 * np.log(1.0 + n_eff * (tau ** 2) / (sigma ** 2)))


def hierarchical_fly_eig(
    n_flies: int,
    networks_per_fly: int,
    tau_fly: float,
    sigma_net: float,
    prior_sd: float,
) -> dict[str, float]:
    """Closed-form hierarchical EIG (nats) and asymptotic per-fly ceiling (n_nets -> inf)."""
    if n_flies < 1 or networks_per_fly < 1:
        raise ValueError(f"n_flies ({n_flies}) and networks_per_fly ({networks_per_fly}) must be >= 1")
    if tau_fly < 0 or sigma_net < 0 or prior_sd < 0:
        raise ValueError("tau_fly, sigma_net, and prior_sd must be non-negative")
    if tau_fly == 0 and sigma_net == 0:
        raise ValueError("At least one of tau_fly or sigma_net must be positive")
    var_mean = (tau_fly ** 2) / n_flies + (sigma_net ** 2) / (n_flies * networks_per_fly)
    eig = float(0.5 * np.log(1.0 + (prior_sd ** 2) / var_mean))
    ceiling = float(0.5 * np.log(1.0 + n_flies * (prior_sd ** 2) / (tau_fly ** 2))) if tau_fly > 0 else float("inf")
    return {"eig_nats": eig, "asymptotic_ceiling_nats": ceiling}


def nested_mc_gaussian_eig(
    n_eff: float,
    tau: float,
    sigma: float = 1.0,
    n_outer: int = 2000,
    n_inner: int = 200,
    seed: int = 0,
) -> float:
    """Nested Monte Carlo EIG estimator for Gaussian-linear model (use n_inner >= 200)."""
    from scipy.special import logsumexp

    rng = np.random.default_rng(seed)
    sd_y = sigma / np.sqrt(n_eff)
    th = rng.normal(0.0, tau, size=n_outer)
    y = th + rng.normal(0.0, sd_y, size=n_outer)
    inner = rng.normal(0.0, tau, size=(n_outer, n_inner))
    num = -0.5 * ((y - th) / sd_y) ** 2
    ll_mat = -0.5 * ((y[:, None] - inner) / sd_y) ** 2
    den = logsumexp(ll_mat, axis=1) - np.log(n_inner)
    return float(np.mean(num - den))


def design_next_experiment(
    candidates: list[dict[str, Any]],
    tau_fly: float = 0.3,
    sigma_net: float = 1.0,
    prior_sd: float = 0.5,
) -> list[dict[str, Any]]:
    """Rank experimental allocations (n_flies, networks_per_fly, cost_hours) by EIG and EIG/cost."""
    out = []
    for c in candidates:
        res = hierarchical_fly_eig(
            n_flies=int(c["n_flies"]),
            networks_per_fly=int(c["networks_per_fly"]),
            tau_fly=tau_fly,
            sigma_net=sigma_net,
            prior_sd=prior_sd,
        )
        cost = float(c.get("cost_hours", 1.0))
        out.append({
            "name": c["name"],
            "n_flies": int(c["n_flies"]),
            "networks_per_fly": int(c["networks_per_fly"]),
            "cost_hours": cost,
            "eig_nats": res["eig_nats"],
            "asymptotic_ceiling_nats": res["asymptotic_ceiling_nats"],
            "eig_per_hour": res["eig_nats"] / max(cost, 1e-9),
            "epistemic_tag": EpistemicStatus.EXPLORATORY.value,
        })
    return sorted(out, key=lambda r: r["eig_per_hour"], reverse=True)

