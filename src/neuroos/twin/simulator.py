"""NeuroTwin: Connectome-constrained circuit simulation, parameter transfer, and calibration."""

from __future__ import annotations

from typing import Any

import numpy as np
import scipy.sparse as sp

from neuroos.core.contracts import CircuitParams, ConnectomeGraph, EpistemicStatus, SimResult


def wrap_angle(angle: np.ndarray | float) -> np.ndarray | float:
    """Wrap angle(s) into (-pi, pi] (via np.angle(np.exp(1j * angle)))."""
    return np.angle(np.exp(1j * np.asarray(angle)))


def transplant_params(
    params: CircuitParams,
    map_indices: np.ndarray,
    refit_offsets: dict[str, float] | None = None,
    target_types: list[str] | None = None,
) -> CircuitParams:
    """Map source neuron parameters onto target neurons via a 1-to-1 target->source index map."""
    g = params.g[map_indices].copy()
    if refit_offsets is not None:
        if target_types is None:
            raise ValueError("target_types must be provided when applying refit_offsets")
        for j, ctype in enumerate(target_types):
            g[j] += refit_offsets.get(ctype, 0.0)
    return CircuitParams(
        source_version=params.source_version,
        gain_type=params.gain_type,
        seed=params.seed,
        noise_level=params.noise_level,
        g=g,
        Wc=params.Wc[:, map_indices].copy(),
        bc=params.bc[map_indices].copy(),
        bv=params.bv[map_indices].copy(),
        R=params.R[map_indices, :].copy(),
        r=params.r.copy(),
        epistemic_tag=params.epistemic_tag,
    )


def advance_microsteps(
    h: np.ndarray,
    W_eff: Any,
    u: np.ndarray,
    *,
    alpha: float = 0.5,
    micro_steps: int = 2,
) -> np.ndarray:
    """Single source of truth for the ChessFly/ConnectomeTwin discrete-time rate update."""
    for _ in range(micro_steps):
        h = (1.0 - alpha) * h + alpha * (np.maximum(h, 0.0) @ W_eff + u)
    return h


def simulate_hold(
    W0: np.ndarray | sp.spmatrix,
    masks: dict[str, np.ndarray],
    params: CircuitParams,
    headings: np.ndarray,
    steps: int = 40,
    cue_steps: int = 5,
    scale: float = 1.0,
    alpha: float = 0.5,
    micro_steps: int = 2,
    use_sparse: bool = False,
    epistemic_tag: EpistemicStatus = EpistemicStatus.ESTABLISHED_V2,
) -> SimResult:
    """Run the 2-microstep leaky ReLU rate network on cued heading-hold trials."""
    if steps <= cue_steps:
        raise ValueError(f"steps ({steps}) must exceed cue_steps ({cue_steps})")
    if cue_steps < 1:
        raise ValueError(f"cue_steps ({cue_steps}) must be >= 1")

    theta = np.asarray(headings, dtype=np.float64)
    n_trials = len(theta)
    n_neurons = W0.shape[0]
    row_scale = scale * np.exp(params.g)
    if use_sparse:
        W_csr = (W0 if sp.issparse(W0) else sp.csr_matrix(W0)).tocsr()
        Wg_sparse = sp.diags(row_scale) @ W_csr
        Wg_dense = None
    else:
        W_arr = W0.toarray() if sp.issparse(W0) else np.asarray(W0, dtype=np.float64)
        Wg_dense = W_arr * row_scale[:, None]
        Wg_sparse = None

    m_er = masks["ER"]
    m_pen = masks["PEN"]
    m_epg = masks["EPG"]

    cue = np.column_stack([np.cos(theta), np.sin(theta), np.ones(n_trials)])
    u_cue = (cue @ params.Wc + params.bc) * m_er + params.bv * m_pen
    u_base = params.bc * m_er + params.bv * m_pen

    h = np.zeros((n_trials, n_neurons), dtype=np.float64)
    decoded = np.empty((n_trials, steps), dtype=np.float64)
    epg_idx = np.flatnonzero(m_epg > 0)
    epg_act = np.empty((n_trials, steps, len(epg_idx)), dtype=np.float64)
    amp = np.empty((n_trials, steps), dtype=np.float64)

    with np.errstate(over="ignore", invalid="ignore"):
        for t in range(steps):
            u = u_cue if t < cue_steps else u_base
            h = advance_microsteps(h, Wg_sparse if use_sparse else Wg_dense, u, alpha=alpha, micro_steps=micro_steps)
            rates = np.maximum(h, 0.0)
            y = (rates * m_epg) @ params.R + params.r
            decoded[:, t] = np.arctan2(y[:, 1], y[:, 0])
            epg_act[:, t, :] = rates[:, epg_idx]
            amp[:, t] = np.linalg.norm(y, axis=1)

    baseline_amp = np.maximum(amp[:, cue_steps - 1 : cue_steps], 1e-12)
    amp_ratio = amp / baseline_amp
    post_err = np.degrees(np.abs(wrap_angle(decoded[:, cue_steps:] - theta[:, None])))
    err_40 = float(np.mean(post_err[:, : max(1, min(40, steps) - cue_steps)]))
    err_200 = float(np.mean(post_err)) if steps >= 200 else None
    readout_flag = np.any(
        (amp_ratio[:, cue_steps:] < 0.5)
        | (amp_ratio[:, cue_steps:] > 2.0)
        | ~np.isfinite(amp_ratio[:, cue_steps:]),
        axis=1,
    )
    diverged = ~np.isfinite(decoded).all(axis=1)

    return SimResult(
        headings=theta,
        decoded_theta=decoded,
        epg_activity=epg_act,
        bump_amplitude_ratio=amp_ratio,
        error_40=err_40,
        error_200=err_200,
        readout_amp_ratio_flag=readout_flag,
        diverged_mask=diverged,
        bump_lost_mask=None,
        bump_lost_definition="chessfly_epg_norm_vs_settled_ring",
        epistemic_tag=epistemic_tag,
    )


def bump_lost_vs_settled_ring(
    ring: np.ndarray,
    W_eff: np.ndarray,
    masks: dict[str, np.ndarray],
    params: CircuitParams,
    horizon: int = 200,
    alpha: float = 0.5,
    micro_steps: int = 2,
) -> np.ndarray:
    """ChessFly bump-loss check: ||relu(h_EPG)|| leaving [0.5, 2.0] * ||relu(h*_EPG)|| over `horizon` steps."""
    if horizon <= 0:
        raise ValueError(f"horizon must be positive, got {horizon}")
    epg = masks["EPG"] > 0
    bias = params.bc * masks["ER"] + params.bv * masks["PEN"]
    h = np.array(ring, dtype=np.float64, copy=True)
    a0 = np.linalg.norm(np.maximum(h[:, epg], 0.0), axis=1)
    lost = a0 <= 0.0
    denom = np.where(a0 > 0.0, a0, np.nan)
    with np.errstate(over="ignore", invalid="ignore"):
        for _ in range(horizon):
            h = advance_microsteps(h, W_eff, bias, alpha=alpha, micro_steps=micro_steps)
            ratio = np.linalg.norm(np.maximum(h[:, epg], 0.0), axis=1) / denom
            lost |= (ratio < 0.5) | (ratio > 2.0) | ~np.isfinite(ratio)
    return lost


def settle_ring(
    W: np.ndarray,
    masks: dict[str, np.ndarray],
    params: CircuitParams,
    n_headings: int = 64,
    cue_steps: int = 5,
    settle_steps: int = 300,
    alpha: float = 0.5,
    micro_steps: int = 2,
    order: str = "angle",
) -> tuple[np.ndarray, np.ndarray, float]:
    """Cue n_headings around the circle and settle with bias-only input to extract the ring manifold."""
    if order not in {"angle", "reference"}:
        raise ValueError(f"order must be 'angle' or 'reference', got {order!r}")
    cue_headings = np.linspace(-np.pi, np.pi, n_headings, endpoint=False, dtype=np.float64)
    n = W.shape[0]
    m_er, m_pen, m_epg = masks["ER"], masks["PEN"], masks["EPG"]
    cue = np.column_stack([np.cos(cue_headings), np.sin(cue_headings), np.ones(n_headings)])
    u_cue = (cue @ params.Wc + params.bc) * m_er + params.bv * m_pen
    u_base = params.bc * m_er + params.bv * m_pen

    h = np.zeros((n_headings, n), dtype=np.float64)
    errs = []
    with np.errstate(over="ignore", invalid="ignore"):
        for t in range(cue_steps + settle_steps):
            u = u_cue if t < cue_steps else u_base
            h = advance_microsteps(h, W, u, alpha=alpha, micro_steps=micro_steps)
            if cue_steps <= t < cue_steps + 35:
                y = (np.maximum(h, 0.0) * m_epg) @ params.R + params.r
                ang = np.arctan2(y[:, 1], y[:, 0])
                errs.append(np.abs(wrap_angle(ang - cue_headings)))

    y_final = (np.maximum(h, 0.0) * m_epg) @ params.R + params.r
    theta = np.arctan2(y_final[:, 1], y_final[:, 0])
    own_err = float(np.degrees(np.mean(errs))) if errs else float("nan")
    if order == "reference":
        return h, theta, own_err
    idx_order = np.argsort(np.mod(theta, 2 * np.pi))
    return h[idx_order], theta[idx_order], own_err


def fit_msd_diffusion(
    bouts: list[np.ndarray],
    dt_s: float,
    max_lag_s: float = 1.5,
    wrapped: bool = True,
) -> tuple[float, float]:
    """Fit MSD(t) = 2*D*t + 2*sigma^2 to bump-angle bouts (from gap4_noorman_drift.py / drift_lib.py)."""
    max_lag = int(round(max_lag_s / dt_s))
    lags = np.arange(1, max_lag + 1)
    msd = np.empty(len(lags), dtype=np.float64)
    for idx, lag in enumerate(lags):
        sq_sum = 0.0
        count = 0
        for bout in bouts:
            if len(bout) <= lag:
                continue
            delta = bout[lag:] - bout[:-lag]
            delta = delta[np.isfinite(delta)]
            if wrapped:
                delta = (delta + np.pi) % (2 * np.pi) - np.pi
            sq_sum += float(np.dot(delta, delta))
            count += int(delta.size)
        if count == 0:
            raise ValueError(f"No valid pairs at lag {lag}")
        msd[idx] = sq_sum / count
    design = np.column_stack([2.0 * lags * dt_s, np.full(len(lags), 2.0)])
    d_est, sigma2 = np.linalg.lstsq(design, msd, rcond=None)[0]
    return float(d_est), float(np.sqrt(max(sigma2, 0.0)))


def _assert_disjoint_splits(
    train_headings: np.ndarray,
    val_headings: np.ndarray,
    test_headings: np.ndarray,
    tol: float = 1e-7,
) -> None:
    """Enforce strictly independent train, validation, and test heading sets."""
    tr = np.asarray(train_headings, dtype=np.float64)
    va = np.asarray(val_headings, dtype=np.float64)
    te = np.asarray(test_headings, dtype=np.float64)
    if len(tr) == 0 or len(va) == 0 or len(te) == 0:
        raise ValueError("train_headings, val_headings, and test_headings must all be non-empty.")
    if np.any(np.abs(wrap_angle(tr[:, None] - va[None, :])) < tol):
        raise ValueError("Data leakage: train_headings and val_headings overlap (mod 2pi).")
    if np.any(np.abs(wrap_angle(tr[:, None] - te[None, :])) < tol):
        raise ValueError("Data leakage: train_headings and test_headings overlap (mod 2pi).")
    if np.any(np.abs(wrap_angle(va[:, None] - te[None, :])) < tol):
        raise ValueError("Data leakage: val_headings and test_headings overlap (mod 2pi).")


def refit_cell_type_gains(
    graph: ConnectomeGraph,
    params: CircuitParams,
    train_headings: np.ndarray,
    val_headings: np.ndarray,
    test_headings: np.ndarray,
    *,
    protocol: str = "cold",
    steps: int = 600,
    restarts: int = 4,
    lr: float = 0.02,
    batch_size: int = 128,
    horizon: int = 40,
    cue_steps: int = 5,
    seed: int = 0,
    device: str = "cpu",
) -> tuple[CircuitParams, dict[str, float], dict[str, Any]]:
    """Refit one log-gain offset per target cell type with isolated generator and disjoint splits."""
    if protocol not in {"orig", "long", "restart", "cold"}:
        raise ValueError(f"Unsupported refit protocol: {protocol}")
    if horizon <= cue_steps:
        raise ValueError(f"horizon ({horizon}) must exceed cue_steps ({cue_steps})")
    _assert_disjoint_splits(train_headings, val_headings, test_headings)

    import torch

    dev = torch.device(device)
    gen = torch.Generator(device=dev).manual_seed(seed)

    th_train = torch.tensor(train_headings, dtype=torch.float32, device=dev)
    th_val = torch.tensor(val_headings, dtype=torch.float32, device=dev)
    th_test = torch.tensor(test_headings, dtype=torch.float32, device=dev)

    W0 = torch.tensor(graph.signed_normalized_matrix(), dtype=torch.float32, device=dev)
    masks = graph.family_masks()
    mER = torch.tensor(masks["ER"], dtype=torch.float32, device=dev)
    mPEN = torch.tensor(masks["PEN"], dtype=torch.float32, device=dev)
    mEPG = torch.tensor(masks["EPG"], dtype=torch.float32, device=dev)
    tid_np, unique_types = graph.type_ids()
    tid = torch.tensor(tid_np, dtype=torch.long, device=dev)

    Wc = torch.tensor(params.Wc, dtype=torch.float32, device=dev)
    bc = torch.tensor(params.bc, dtype=torch.float32, device=dev)
    bv = torch.tensor(params.bv, dtype=torch.float32, device=dev)
    R = torch.tensor(params.R, dtype=torch.float32, device=dev)
    r = torch.tensor(params.r, dtype=torch.float32, device=dev)
    g0 = (
        torch.zeros(graph.n_neurons, dtype=torch.float32, device=dev)
        if protocol == "cold"
        else torch.tensor(params.g, dtype=torch.float32, device=dev)
    )

    n_restarts = 1 if protocol in {"orig", "long"} else restarts
    best_val = float("inf")
    best_delta = np.zeros(len(unique_types), dtype=np.float64)
    diverged_restarts = 0
    eff_batch = min(batch_size, len(th_train))

    def _run_batch(th_b: torch.Tensor, g_vec: torch.Tensor) -> torch.Tensor:
        W = W0 * torch.exp(g_vec)[:, None]
        cue = torch.stack([torch.cos(th_b), torch.sin(th_b), torch.ones_like(th_b)], -1)
        u_cue = (cue @ Wc + bc) * mER + bv * mPEN
        u_base = bc * mER + bv * mPEN
        h = torch.zeros(len(th_b), W0.shape[0], device=dev)
        outs = []
        for t in range(horizon):
            u = u_cue if t < cue_steps else u_base
            for _ in range(2):
                h = 0.5 * h + 0.5 * (torch.relu(h) @ W + u)
            outs.append((torch.relu(h) * mEPG) @ R + r)
        return torch.stack(outs, 1)

    def _eval_error(th_e: torch.Tensor, g_vec: torch.Tensor) -> float:
        with torch.no_grad():
            pred = _run_batch(th_e, g_vec)
            ang = torch.atan2(pred[..., 1], pred[..., 0])
            diff = torch.remainder(ang[:, cue_steps:] - th_e[:, None] + np.pi, 2 * np.pi) - np.pi
            return float(torch.rad2deg(diff.abs()).mean().item())

    for rs in range(n_restarts):
        if protocol in {"orig", "long"} or (protocol == "restart" and rs == 0):
            d_init = torch.zeros(len(unique_types), device=dev)
        else:
            d_init = 0.5 * torch.randn(len(unique_types), generator=gen, device=dev)
        delta = d_init.clone().detach().requires_grad_(True)
        opt = torch.optim.Adam([delta], lr=lr)
        for _ in range(steps):
            idx = torch.randint(len(th_train), (eff_batch,), generator=gen, device=dev)
            th_b = th_train[idx]
            pred = _run_batch(th_b, g0 + delta[tid])
            tgt = torch.stack([torch.cos(th_b), torch.sin(th_b)], -1)[:, None, :]
            loss = ((pred - tgt) ** 2).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()

        val_err = _eval_error(th_val, g0 + delta[tid])
        if not np.isfinite(val_err):
            diverged_restarts += 1
        elif val_err < best_val:
            best_val = val_err
            best_delta = delta.detach().cpu().numpy().astype(np.float64)

    if diverged_restarts == n_restarts:
        raise RuntimeError(f"All {n_restarts} refit restarts diverged (non-finite validation error)")
    g_final = g0.cpu().numpy().astype(np.float64) + best_delta[tid_np]
    test_err = _eval_error(th_test, torch.tensor(g_final, dtype=torch.float32, device=dev))
    offsets = {ctype: float(best_delta[i]) for i, ctype in enumerate(unique_types)}

    updated = CircuitParams(
        source_version=params.source_version,
        gain_type="celltype_refit",
        seed=seed,
        noise_level=params.noise_level,
        g=g_final,
        Wc=params.Wc.copy(),
        bc=params.bc.copy(),
        bv=params.bv.copy(),
        R=params.R.copy(),
        r=params.r.copy(),
        epistemic_tag=EpistemicStatus.V3_AUDIT,
    )
    metrics = {
        "best_val_error": float(best_val),
        "test_error": float(test_err),
        "diverged_restarts": int(diverged_restarts),
        "n_restarts": int(n_restarts),
        "device": str(dev),
    }
    return updated, offsets, metrics
