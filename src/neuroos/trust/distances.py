"""NeuroTrust: Wiring-only compass positioning, angular map distances, and Fix A depth matching."""

from __future__ import annotations

import numpy as np
import pandas as pd

from neuroos.core.contracts import ConnectomeGraph

GROUPS = ["EPG", "PEN_a", "PEN_b", "PEG", "Delta7"]
ALL_GROUPS = GROUPS + ["ER"]
NB = 8


def _group_of(types: pd.Series) -> np.ndarray:
    return types.astype(str).str.extract(r"^(EPG|PEN_a|PEN_b|PEG|Delta7|ER)")[0].to_numpy()


def infer_compass_positions(A: np.ndarray, types: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Infer EPG compass angles via classical MDS and anchor partner families by circular mean."""
    g = _group_of(types)
    ang = np.full(len(types), np.nan, dtype=np.float64)
    epg = np.flatnonzero(g == "EPG")
    X = np.c_[A[epg], A[:, epg].T].astype(float)
    X = X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)
    S = X @ X.T
    Sc = S - S.mean(0) - S.mean(1)[:, None] + S.mean()
    _, V = np.linalg.eigh(Sc)
    # Note: unscaled top-2 eigenvectors suffice because only atan2(V[:, 1], V[:, 0]) is used.
    V = V[:, ::-1][:, :2]
    ang[epg] = np.arctan2(V[:, 1], V[:, 0])
    for grp in GROUPS[1:]:
        rows = np.flatnonzero(g == grp)
        W = A[np.ix_(rows, epg)] + A[np.ix_(epg, rows)].T
        w_sum = W.sum(1)
        z = (W * np.exp(1j * ang[epg])[None, :]).sum(1)
        ang[rows] = np.where(w_sum > 0, np.angle(z), np.nan)
    return g, ang


def angular_maps(A: np.ndarray, g: np.ndarray, ang: np.ndarray, reflect: bool = False) -> dict[tuple[str, str], np.ndarray]:
    """Compute 8-bin normalized angular offset profiles per directed pathway, excluding NaN angles."""
    a = -ang if reflect else ang
    out: dict[tuple[str, str], np.ndarray] = {}
    for p in GROUPS:
        for q in GROUPS:
            i = np.flatnonzero((g == p) & np.isfinite(a))
            j = np.flatnonzero((g == q) & np.isfinite(a))
            if not len(i) or not len(j):
                continue
            W = A[np.ix_(i, j)]
            if W.sum() == 0:
                continue
            d = np.angle(np.exp(1j * (a[j][None, :] - a[i][:, None])))
            b = np.clip(((d + np.pi) / (2.0 * np.pi) * NB).astype(int), 0, NB - 1)
            prof = np.bincount(b.ravel(), weights=W.ravel(), minlength=NB)
            out[(p, q)] = prof / prof.sum()
    return out


def type_shares(A: np.ndarray, g: np.ndarray) -> np.ndarray:
    """Compute presynaptic family share of each postsynaptic family's total input."""
    M = np.array([[A[np.ix_(g == x, g == y)].sum() for y in ALL_GROUPS] for x in ALL_GROUPS], dtype=np.float64)
    return M / np.maximum(M.sum(0, keepdims=True), 1e-12)


def map_distance(
    m1: dict[tuple[str, str], np.ndarray],
    m2: dict[tuple[str, str], np.ndarray],
    s1: np.ndarray,
    s2: np.ndarray,
) -> float:
    """Total-variation distance between angular profiles, weighted by mean pathway input share."""
    d, w = 0.0, 0.0
    for (p, q), v in m1.items():
        if (p, q) not in m2:
            continue
        wt = 0.5 * (s1[ALL_GROUPS.index(p), ALL_GROUPS.index(q)] + s2[ALL_GROUPS.index(p), ALL_GROUPS.index(q)])
        d += wt * 0.5 * float(np.abs(v - m2[(p, q)]).sum())
        w += wt
    return float(d / w) if w > 0 else float("nan")


def wiring_map_distance(
    graph_a: ConnectomeGraph,
    graph_b: ConnectomeGraph,
    reference: ConnectomeGraph | None = None,
) -> float:
    """Compute oriented wiring-map distance between two ConnectomeGraphs."""
    Aa = graph_a.adjacency.toarray().astype(np.float64)
    Ab = graph_b.adjacency.toarray().astype(np.float64)
    ga, ang_a = infer_compass_positions(Aa, graph_a.neurons["type"])
    gb, ang_b = infer_compass_positions(Ab, graph_b.neurons["type"])
    sa, sb = type_shares(Aa, ga), type_shares(Ab, gb)

    if reference is not None:
        Ar = reference.adjacency.toarray().astype(np.float64)
        gr, ang_r = infer_compass_positions(Ar, reference.neurons["type"])
        sr = type_shares(Ar, gr)
        mr = angular_maps(Ar, gr, ang_r, reflect=False)
        ma = min((angular_maps(Aa, ga, ang_a, r) for r in (False, True)), key=lambda m: map_distance(mr, m, sr, sa))
        mb = min((angular_maps(Ab, gb, ang_b, r) for r in (False, True)), key=lambda m: map_distance(mr, m, sr, sb))
        return map_distance(ma, mb, sa, sb)

    ma = angular_maps(Aa, ga, ang_a, reflect=False)
    return min(map_distance(ma, angular_maps(Ab, gb, ang_b, r), sa, sb) for r in (False, True))


def depth_matched_distance(
    graph_a: ConnectomeGraph,
    graph_b: ConnectomeGraph,
    target_depth: float | None = None,
    thresh: int = 5,
    reps: int = 20,
    seed: int = 0,
) -> dict[str, float]:
    """Fix A: binomial-thin both graphs to common synapse depth and threshold >=5, subtracting noise floor."""
    rng = np.random.default_rng(seed)
    Aa = graph_a.adjacency.toarray().astype(np.int64)
    Ab = graph_b.adjacency.toarray().astype(np.int64)
    depth = float(target_depth if target_depth is not None else min(Aa.sum(), Ab.sum()))
    pa, pb = min(1.0, depth / Aa.sum()), min(1.0, depth / Ab.sum())

    def _thin(A: np.ndarray, p: float) -> np.ndarray:
        B = rng.binomial(A, p).astype(np.float64)
        B[B < thresh] = 0.0
        return B

    dists, floor_a, floor_b = [], [], []
    for _ in range(reps):
        A1, A2 = _thin(Aa, pa), _thin(Aa, pa)
        B1, B2 = _thin(Ab, pb), _thin(Ab, pb)

        ga1, ang_a1 = infer_compass_positions(A1, graph_a.neurons["type"])
        ga2, ang_a2 = infer_compass_positions(A2, graph_a.neurons["type"])
        gb1, ang_b1 = infer_compass_positions(B1, graph_b.neurons["type"])
        gb2, ang_b2 = infer_compass_positions(B2, graph_b.neurons["type"])

        sa1, sa2 = type_shares(A1, ga1), type_shares(A2, ga2)
        sb1, sb2 = type_shares(B1, gb1), type_shares(B2, gb2)

        ma1 = angular_maps(A1, ga1, ang_a1, reflect=False)
        ma2 = min((angular_maps(A2, ga2, ang_a2, r) for r in (False, True)), key=lambda m: map_distance(ma1, m, sa1, sa2))
        mb1 = min((angular_maps(B1, gb1, ang_b1, r) for r in (False, True)), key=lambda m: map_distance(ma1, m, sa1, sb1))
        mb2 = min((angular_maps(B2, gb2, ang_b2, r) for r in (False, True)), key=lambda m: map_distance(mb1, m, sb1, sb2))

        dists.append(map_distance(ma1, mb1, sa1, sb1))
        floor_a.append(map_distance(ma1, ma2, sa1, sa2))
        floor_b.append(map_distance(mb1, mb2, sb1, sb2))

    mean_dist = float(np.mean(dists))
    mean_floor = 0.5 * (float(np.mean(floor_a)) + float(np.mean(floor_b)))
    return {
        "raw_thinned_mean": mean_dist,
        "noise_floor_mean": mean_floor,
        "excess_mean": mean_dist - mean_floor,
        "depth": depth,
        "threshold": float(thresh),
        "reps": float(reps),
    }
