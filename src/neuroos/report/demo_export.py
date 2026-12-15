"""NeuroOS demo-export: bundle parity-tested outputs for A/B/C cases under 10 MB."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.report.generator import _git_commit_hash, _parse_source_network, _resolve_references_dir, robustness_report
from neuroos.trust.distances import infer_compass_positions
from neuroos.twin.simulator import advance_microsteps, bump_lost_vs_settled_ring, settle_ring, wrap_angle

DEMO_CASES: dict[str, tuple[str, str, float]] = {
    "A": ("mcns|neuron|0|0.0", "mcns_neuprint", 0.02),
    "B": ("mcns|neuron|0|0.0", "fafb", 0.02),
    "C": ("mcns|neuron|0|0.5", "fafb", 0.02),
}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _chessfly_commit(ref_dir: Path) -> str:
    cf_dir = ref_dir / "chessfly"
    try:
        out = subprocess.check_output(
            ["git", "-C", str(cf_dir), "rev-parse", "--short=7", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if out:
            return out
    except Exception:
        pass
    return "unknown"


def _write_compact_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")


def _simulate_200_trajectory(
    ring: np.ndarray,
    W_eff: np.ndarray,
    masks: dict[str, np.ndarray],
    params: Any,
    *,
    start_idx: int = 0,
    horizon: int = 200,
    alpha: float = 0.5,
    micro_steps: int = 2,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Run 200-step evolution from settled ring, returning (all_theta_end, all_ratio_end, trace_firing, trace_theta)."""
    epg = masks["EPG"] > 0
    bias = params.bc * masks["ER"] + params.bv * masks["PEN"]
    h = np.array(ring, dtype=np.float64, copy=True)
    a0 = np.linalg.norm(np.maximum(h[:, epg], 0.0), axis=1)

    trace_firing = np.empty((horizon, ring.shape[1]), dtype=np.float32)
    trace_theta = np.empty(horizon, dtype=np.float64)

    with np.errstate(over="ignore", invalid="ignore"):
        for t in range(horizon):
            h = advance_microsteps(h, W_eff, bias, alpha=alpha, micro_steps=micro_steps)
            firing_t = np.maximum(h[start_idx], 0.0)
            trace_firing[t] = firing_t.astype(np.float32)
            act_epg_t = firing_t[epg]
            xy_t = act_epg_t @ params.R[epg] + params.r
            trace_theta[t] = float(np.arctan2(xy_t[1], xy_t[0]))

        act_end = np.maximum(h[:, epg], 0.0)
        a_end = np.linalg.norm(act_end, axis=1)
        ratio = np.divide(a_end, a0, out=np.full_like(a0, np.nan), where=a0 > 0)
        xy = act_end @ params.R[epg] + params.r
        theta_end = np.arctan2(xy[:, 1], xy[:, 0])

    return theta_end, ratio, trace_firing, trace_theta


def export_demo(
    out_dir: str | Path,
    *,
    cases: tuple[str, ...] = ("A", "B", "C"),
    references_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Export demo JSON bundles (activity, outcomes, diff_edges, report) and manifest.json."""
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    ref_dir = _resolve_references_dir(references_dir)
    adapter = ChessFlyZipAdapter(ref_dir)

    written_files: list[Path] = []
    case_summaries: dict[str, Any] = {}

    for case_id in cases:
        if case_id not in DEMO_CASES:
            raise KeyError(f"Unknown demo case {case_id!r}; expected one of {tuple(DEMO_CASES)}")
        source_network, target_version, scale = DEMO_CASES[case_id]
        source_version, _gain_type, seed, noise_level = _parse_source_network(source_network)

        case_dir = out_path / case_id
        case_dir.mkdir(parents=True, exist_ok=True)

        # 1. report.json (exact same pipeline as `neuroos report`)
        report = robustness_report(
            source_network,
            target_version,
            scale=scale,
            references_dir=ref_dir,
        )
        report_path = case_dir / "report.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        written_files.append(report_path)

        # Load source/target graphs and parameters
        g_src = adapter.load_graph(source_version)
        g_tgt = adapter.load_graph(target_version)
        params = adapter.load_stage4d_params(source_version, seed=seed, noise_level=noise_level)
        mapped = adapter.load_target_in_source_order(source_version, target_version)
        masks = g_src.family_masks()

        W_base = g_src.signed_normalized_matrix() * np.exp(params.g)[:, None]
        W_tgt_mapped = g_tgt.signed_normalized_matrix()[np.ix_(mapped, mapped)] * np.exp(params.g)[:, None]
        W_pert = W_base + float(scale) * (W_tgt_mapped - W_base)

        ring, theta, _ = settle_ring(W_base, masks, params, n_headings=64)
        _, ang = infer_compass_positions(g_src.adjacency.toarray().astype(np.float64), g_src.neurons["type"])

        # 2. activity.json (per-step firing of every neuron, original vs swapped, float32 rounded to 4 decimals)
        start_idx = 0
        theta_base, _ratio_base, fire_orig, angle_orig = _simulate_200_trajectory(
            ring, W_base, masks, params, start_idx=start_idx, horizon=200
        )
        theta_pert, ratio_pert, fire_swap, angle_swap = _simulate_200_trajectory(
            ring, W_pert, masks, params, start_idx=start_idx, horizon=200
        )

        section_statuses = {name: sec["label"] for name, sec in report["sections"].items()}
        demo_notes = "ring_angles inferred from wiring; null for ER ring neurons. Weights include presynaptic gains exp(g)."

        neuron_ids = [str(bid) for bid in g_src.neurons["bodyId"]]
        ring_angles = [None if not np.isfinite(a) else round(float(a), 4) for a in ang]
        activity_payload = {
            "case": case_id,
            "source_network": source_network,
            "target_version": target_version,
            "scale": float(scale),
            "status": section_statuses,
            "notes": demo_notes,
            "start_index": start_idx,
            "initial_heading_rad": round(float(theta[start_idx]), 4),
            "neuron_ids": neuron_ids,
            "ring_angles": ring_angles,
            "original": [[0 if v == 0.0 else round(float(v), 4) for v in row] for row in fire_orig],
            "swapped": [[0 if v == 0.0 else round(float(v), 4) for v in row] for row in fire_swap],
        }
        activity_path = case_dir / "activity.json"
        _write_compact_json(activity_path, activity_payload)
        written_files.append(activity_path)

        # 3. outcomes.json (bump angle over time, drift, bump loss, failure type)
        lost_pert = bump_lost_vs_settled_ring(ring, W_pert, masks, params, horizon=200)
        heading_diff = np.abs(wrap_angle(theta_pert - theta_base))
        drift_thresh = float(np.deg2rad(15.0))

        failure_types: list[str] = []
        for idx in range(len(ring)):
            if lost_pert[idx]:
                r_end = ratio_pert[idx]
                failure_types.append("collapse" if (np.isfinite(r_end) and r_end < 1.0) else "runaway")
            elif not np.isfinite(heading_diff[idx]) or heading_diff[idx] > drift_thresh:
                failure_types.append("drift")
            else:
                failure_types.append("intact")

        outcomes_payload = {
            "case": case_id,
            "status": section_statuses,
            "notes": demo_notes,
            "start_index": start_idx,
            "bump_angle_original_rad": [None if not np.isfinite(v) else round(float(v), 5) for v in angle_orig],
            "bump_angle_swapped_rad": [None if not np.isfinite(v) else round(float(v), 5) for v in angle_swap],
            "drift_rad": report["sections"]["drift_prediction"]["predicted_change_200"],
            "bump_loss": [bool(x) for x in lost_pert],
            "failure_types": failure_types,
            "failure_counts": report["sections"]["failure_type_simulation"]["counts"],
        }
        outcomes_path = case_dir / "outcomes.json"
        _write_compact_json(outcomes_path, outcomes_payload)
        written_files.append(outcomes_path)

        # 4. diff_edges.json (edges that changed between source and target)
        rows, cols = np.nonzero(np.abs(W_tgt_mapped - W_base) > 1e-9)
        edges = [
            [
                neuron_ids[int(r)],
                neuron_ids[int(c)],
                0 if W_base[r, c] == 0.0 else round(float(W_base[r, c]), 5),
                0 if W_tgt_mapped[r, c] == 0.0 else round(float(W_tgt_mapped[r, c]), 5),
            ]
            for r, c in zip(rows, cols)
        ]
        diff_edges_payload = {
            "case": case_id,
            "source_version": source_version,
            "target_version": target_version,
            "columns": ["pre_id", "post_id", "old_weight", "new_weight"],
            "n_changed": len(edges),
            "edges": edges,
        }
        diff_edges_path = case_dir / "diff_edges.json"
        _write_compact_json(diff_edges_path, diff_edges_payload)
        written_files.append(diff_edges_path)

        case_summaries[case_id] = {
            "source_network": source_network,
            "target_version": target_version,
            "scale": float(scale),
        }

    try:
        neuroos_version = importlib.metadata.version("neuroos")
    except importlib.metadata.PackageNotFoundError:
        from neuroos import __version__ as neuroos_version

    manifest = {
        "neuroos_version": neuroos_version,
        "git_commit": _git_commit_hash(ref_dir.parent),
        "chessfly_commit": _chessfly_commit(ref_dir),
        "cases": case_summaries,
        "files": {
            p.relative_to(out_path).as_posix(): _sha256_file(p)
            for p in sorted(written_files)
        },
    }
    manifest_path = out_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
