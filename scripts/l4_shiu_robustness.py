"""L4 Shiu et al. (2024) sugar->MN9 robustness experiment across realistic connectome errors."""

from __future__ import annotations

import argparse
import html
import json
import tempfile
import time
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from neuroos.adapters.lif_shiu import (
    SHIU_PINNED_COMMIT,
    ShiuCircuitSpec,
    filter_stim_ids_for_completeness,
    simulate_shiu_lif,
)
from neuroos.core.circuit import CircuitData
from neuroos.perturb import (
    DISCLAIMER,
    transmitter_sign_flip,
    weight_dependent_dropout,
)
from neuroos.report.verdict import robustness_verdict

MN9_ID = "720575940660219265"
SUGAR_GRN_IDS: tuple[int, ...] = (
    720575940624963786,
    720575940630233916,
    720575940637568838,
    720575940638202345,
    720575940617000768,
    720575940630797113,
    720575940632889389,
    720575940621754367,
    720575940621502051,
    720575940640649691,
    720575940639332736,
    720575940616885538,
    720575940639198653,
    720575940624900494,
    720575940619683936,
    720575940613601698,
    720575940625386410,
    720575940628853239,
    720575940628981140,
    720575940611875570,
    720575940635473851,
)
DEFAULT_TECHNICAL_P95_MARGIN_HZ = 2.2
CONDITIONS = (
    "cross_individual_upper_bound",
    "transmitter_sign_flip",
    "combined",
)
SWEEP_KEEP_PROBS: tuple[float, ...] = (1.0, 0.95, 0.9, 0.8, 0.7, 0.5)
CURVE_MIX_NOTE = (
    "Empirical survival curve mixes biological variability and reconstruction error "
    "(mcns male vs fafb female, compass circuit only). "
    "Thresholded B>=5 dropout is labeled cross_individual_upper_bound."
)


def _shiu_conn_to_circuit(
    comp_csv: Path,
    conn_parquet: Path,
    name: str = "v783",
    nt_csv: Path | None = None,
) -> tuple[CircuitData, list[str], str]:
    import pyarrow.parquet as pq

    comp_df = pd.read_csv(comp_csv)
    id_col = "flywire_id" if "flywire_id" in comp_df.columns else comp_df.columns[0]
    comp_ids = comp_df[id_col].astype(str).tolist()
    nt_col = "nt_type" if "nt_type" in comp_df.columns else None
    type_col = "cell_type" if "cell_type" in comp_df.columns else ("type" if "type" in comp_df.columns else None)

    neurons = pd.DataFrame(
        {
            "id": comp_ids,
            "type": comp_df[type_col].fillna("").astype(str).tolist() if type_col else [""] * len(comp_ids),
            "instance": comp_ids,
        }
    )

    schema_cols = pq.read_schema(conn_parquet).names
    pre_id_col = "Presynaptic_ID" if "Presynaptic_ID" in schema_cols else ("pre" if "pre" in schema_cols else schema_cols[0])
    post_id_col = "Postsynaptic_ID" if "Postsynaptic_ID" in schema_cols else ("post" if "post" in schema_cols else schema_cols[1])
    w_col = "Excitatory x Connectivity" if "Excitatory x Connectivity" in schema_cols else ("weight" if "weight" in schema_cols else schema_cols[2])

    conn_df = pd.read_parquet(conn_parquet, columns=[pre_id_col, post_id_col, w_col])
    raw_w = pd.to_numeric(conn_df[w_col], errors="raise").to_numpy(dtype=np.float64)
    signs = np.where(raw_w < 0.0, -1.0, 1.0)
    edges = pd.DataFrame(
        {
            "pre": conn_df[pre_id_col].astype(str),
            "post": conn_df[post_id_col].astype(str),
            "weight": np.abs(raw_w),
            "sign": signs,
        }
    )
    del conn_df, raw_w

    if nt_csv is not None:
        nt_path = Path(nt_csv)
        sep = "\t" if nt_path.suffix.lower() in {".tsv", ".txt"} else ","
        nt_df = pd.read_csv(nt_path, sep=sep)
        if "root_id" not in nt_df.columns or "top_nt" not in nt_df.columns:
            raise KeyError(f"NT CSV {nt_csv} must contain 'root_id' and 'top_nt' columns")
        nt_map = pd.Series(
            nt_df["top_nt"].fillna("").astype(str).to_numpy(),
            index=nt_df["root_id"].astype(str),
        )
        nt_map = nt_map[~nt_map.index.duplicated(keep="first")]
        edges["neurotransmitter"] = edges["pre"].map(nt_map).fillna("")
        nt_labels_note = f"provided ({Path(nt_csv).name})"
    elif nt_col is not None:
        nt_map = pd.Series(
            comp_df[nt_col].fillna("").astype(str).to_numpy(),
            index=comp_ids,
        )
        nt_map = nt_map[~nt_map.index.duplicated(keep="first")]
        edges["neurotransmitter"] = edges["pre"].map(nt_map).fillna("")
        nt_labels_note = f"from completeness ({nt_col})"
    else:
        nt_labels_note = "none, uniform flip rate used"

    return CircuitData(edges=edges, neurons=neurons, name=name), comp_ids, nt_labels_note


def _circuit_to_shiu_parquet(
    circuit: CircuitData,
    out_parquet: Path,
    comp_ids: Sequence[str],
) -> None:
    comp_index = pd.Index([str(x) for x in comp_ids])
    if not comp_index.is_unique:
        raise ValueError("Completeness CSV contains duplicate neuron IDs")

    pre_idx = comp_index.get_indexer(circuit.edges["pre"].astype(str).to_numpy()).astype(np.int64, copy=False)
    if (pre_idx < 0).any():
        bad = circuit.edges.loc[pre_idx < 0, "pre"].iloc[0]
        raise ValueError(f"Presynaptic ID {bad!r} not found in completeness CSV")

    post_idx = comp_index.get_indexer(circuit.edges["post"].astype(str).to_numpy()).astype(np.int64, copy=False)
    if (post_idx < 0).any():
        bad = circuit.edges.loc[post_idx < 0, "post"].iloc[0]
        raise ValueError(f"Postsynaptic ID {bad!r} not found in completeness CSV")

    signs = (
        circuit.edges["sign"].to_numpy(dtype=np.float64)
        if "sign" in circuit.edges.columns
        else np.ones(len(circuit.edges), dtype=np.float64)
    )
    signed_w = circuit.edges["weight"].to_numpy(dtype=np.float64) * signs
    if len(signed_w) == 0 or np.all(np.isfinite(signed_w) & (signed_w == np.trunc(signed_w))):
        w_out: np.ndarray = signed_w.astype(np.int64)
    else:
        w_out = signed_w.astype(np.float64)

    df = pd.DataFrame(
        {
            "Presynaptic_Index": pre_idx,
            "Postsynaptic_Index": post_idx,
            "Excitatory x Connectivity": w_out,
        }
    )
    df.to_parquet(out_parquet, index=False)


def _apply_condition(
    circuit: CircuitData,
    condition: str,
    seed: int,
    empirical_curve: dict[str, Any],
) -> tuple[CircuitData, dict[str, Any]]:
    if condition == "cross_individual_upper_bound":
        pert, prov = weight_dependent_dropout(circuit, seed=seed, preset="empirical", curve=empirical_curve)
        return pert, {"edges_outside_curve_bins": prov.parameters["edges_outside_curve_bins"]}
    if condition == "transmitter_sign_flip":
        pert, _ = transmitter_sign_flip(circuit, seed=seed)
        return pert, {}
    if condition == "combined":
        c1, p1 = weight_dependent_dropout(circuit, seed=seed, preset="empirical", curve=empirical_curve)
        c2, _ = transmitter_sign_flip(c1, seed=seed)
        return c2, {"edges_outside_curve_bins": p1.parameters["edges_outside_curve_bins"]}
    raise ValueError(f"Unknown condition: {condition!r}")


def _binomial_synapse_thinning(
    circuit: CircuitData,
    keep_prob: float,
    seed: int,
) -> CircuitData:
    """Thin each edge's synapse count binomially with per-synapse survival probability keep_prob."""
    if keep_prob >= 1.0:
        return circuit
    if keep_prob <= 0.0:
        empty_edges = circuit.edges.iloc[0:0].copy()
        return CircuitData(edges=empty_edges, neurons=circuit.neurons.copy(), name=f"{circuit.name}_thin_0")
    rng = np.random.default_rng(seed)
    weights = np.maximum(0, np.round(circuit.edges["weight"].to_numpy(dtype=np.float64))).astype(np.int64)
    thinned = rng.binomial(weights, float(keep_prob)).astype(np.float64)
    keep = thinned > 0.0
    kept_edges = circuit.edges.loc[keep].copy()
    kept_edges["weight"] = thinned[keep]
    kept_edges.reset_index(drop=True, inplace=True)
    return CircuitData(
        edges=kept_edges,
        neurons=circuit.neurons.copy(),
        name=f"{circuit.name}_thin_{keep_prob}",
    )


def _dry_run_simulate(circuit: CircuitData, seed: int) -> dict[str, float]:
    """Fast synthetic LIF-like rate proxy for --dry-run CI testing."""
    rng = np.random.default_rng(seed)
    in_w = circuit.edges.copy()
    signs = in_w["sign"].to_numpy(dtype=np.float64) if "sign" in in_w.columns else np.ones(len(in_w))
    in_w["signed_w"] = in_w["weight"].to_numpy(dtype=np.float64) * signs
    by_post = in_w.groupby("post")["signed_w"].sum().to_dict()
    rates: dict[str, float] = {}
    for nid in circuit.neurons["id"].tolist():
        base = max(0.0, 2.0 * float(by_post.get(nid, 0.0)))
        rates[str(nid)] = max(0.0, base + float(rng.normal(0.0, 0.1)))
    return rates


def _make_dry_run_inputs(tmp_dir: Path) -> tuple[Path, Path, dict[str, Any]]:
    grn_ids = [str(x) for x in SUGAR_GRN_IDS[:16]]
    ids = [MN9_ID] + grn_ids + [f"n{i}" for i in range(44)]
    rows = []
    for i in range(1, len(ids)):
        rows.append({"pre": ids[i], "post": MN9_ID, "weight": 8.0, "sign": 1.0, "neurotransmitter": "ACH"})
        rows.append({"pre": ids[i], "post": ids[(i % (len(ids) - 1)) + 1], "weight": 6.0 if i % 5 else 2.0, "sign": -1.0 if i % 3 == 0 else 1.0, "neurotransmitter": "GABA" if i % 3 == 0 else "GLUT"})
    comp_csv = tmp_dir / "dry_comp.csv"
    conn_pq = tmp_dir / "dry_conn.parquet"
    pd.DataFrame({"flywire_id": ids, "cell_type": ["MN9"] + ["GRN"] * 16 + ["IN"] * 44}).to_csv(comp_csv, index=False)
    edf = pd.DataFrame(rows)
    edf[["pre", "post", "weight"]].to_parquet(conn_pq, index=False)
    curve = {
        "circuit_a": "dry_a",
        "circuit_b": "dry_b",
        "overall_survival": 0.75,
        "bins": [
            {"w_min": 1.0, "w_max": 2.0, "survival_fraction": None},
            {"w_min": 3.0, "w_max": 10.0, "survival_fraction": 0.6},
            {"w_min": 11.0, "w_max": None, "survival_fraction": 0.9},
        ],
    }
    return comp_csv, conn_pq, curve


def _spearman_rates(base: dict[str, float], pert: dict[str, float], ids: Sequence[str]) -> float | None:
    x = np.array([float(base.get(nid, 0.0)) for nid in ids], dtype=np.float64)
    y = np.array([float(pert.get(nid, 0.0)) for nid in ids], dtype=np.float64)
    if x.size < 2 or np.all(x == x[0]) or np.all(y == y[0]):
        return None
    rho, _ = spearmanr(x, y)
    return float(rho) if np.isfinite(rho) else None


def _render_mn9_bar_chart_svg(
    baseline_hz: float,
    results: dict[str, Any],
    sweep: dict[str, Any],
    margin_hz: float,
) -> str:
    bars: list[tuple[str, float, str]] = [("baseline", baseline_hz, "#64748b")]
    for cond, res in results.items():
        val = float(np.mean(res["mn9_rates_hz"]))
        verdict = res["verdict"]["verdict"]
        color = "#16a34a" if verdict == "ROBUST" else ("#dc2626" if verdict == "FRAGILE" else "#2563eb")
        bars.append((cond, val, color))
    for row in sweep["by_p"]:
        val = float(row["mean_mn9_hz"])
        color = "#dc2626" if row["exceeds_margin"] else "#0891b2"
        bars.append((f"thin p={row['p']:g}", val, color))

    max_val = max([1.0, baseline_hz + margin_hz] + [v for _, v, _ in bars])
    width = 960
    height = 280
    pad_l, pad_r, pad_t, pad_b = 56, 20, 24, 96
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    n = len(bars)
    slot_w = plot_w / max(n, 1)
    bar_w = max(16.0, slot_w * 0.62)

    def y_pos(v: float) -> float:
        return pad_t + plot_h * (1.0 - max(0.0, v) / max_val)

    parts = [
        f"<svg viewBox='0 0 {width} {height}' width='100%' style='max-width:{width}px;background:#f8fafc;border:1px solid #cbd5e1;border-radius:6px'>",
        f"<line x1='{pad_l}' y1='{pad_t}' x2='{pad_l}' y2='{pad_t + plot_h}' stroke='#334155' stroke-width='1'/>",
        f"<line x1='{pad_l}' y1='{pad_t + plot_h}' x2='{width - pad_r}' y2='{pad_t + plot_h}' stroke='#334155' stroke-width='1'/>",
        f"<text x='14' y='{pad_t + plot_h / 2:.1f}' transform='rotate(-90 14 {pad_t + plot_h / 2:.1f})' font-size='12' text-anchor='middle' fill='#334155'>MN9 Rate (Hz)</text>",
    ]
    # Baseline +/- margin dashed lines
    yb = y_pos(baseline_hz)
    parts.append(f"<line x1='{pad_l}' y1='{yb:.1f}' x2='{width - pad_r}' y2='{yb:.1f}' stroke='#475569' stroke-dasharray='4,4' stroke-width='1'/>")
    for bound in (baseline_hz + margin_hz, max(0.0, baseline_hz - margin_hz)):
        ym = y_pos(bound)
        parts.append(f"<line x1='{pad_l}' y1='{ym:.1f}' x2='{width - pad_r}' y2='{ym:.1f}' stroke='#94a3b8' stroke-dasharray='2,3' stroke-width='1'/>")

    for i, (label, val, color) in enumerate(bars):
        cx = pad_l + (i + 0.5) * slot_w
        x = cx - bar_w / 2.0
        y = y_pos(val)
        h = max(0.0, pad_t + plot_h - y)
        parts.append(f"<rect x='{x:.1f}' y='{y:.1f}' width='{bar_w:.1f}' height='{h:.1f}' fill='{color}' rx='2'/>")
        parts.append(f"<text x='{cx:.1f}' y='{max(pad_t + 10, y - 4):.1f}' font-size='10' text-anchor='middle' fill='#0f172a'>{val:.1f}</text>")
        parts.append(
            f"<text x='{cx:.1f}' y='{pad_t + plot_h + 12}' transform='rotate(30 {cx:.1f} {pad_t + plot_h + 12})' "
            f"font-size='10' text-anchor='start' fill='#334155'>{html.escape(label)}</text>"
        )
    parts.append("</svg>")
    return "\n".join(parts)


def run_l4_robustness(
    *,
    comp_csv: Path | None = None,
    conn_parquet: Path | None = None,
    curve_json: Path | None = None,
    nt_csv: Path | None = None,
    out_dir: Path,
    seeds: Sequence[int] = tuple(range(10)),
    sweep_n_seeds: int = 5,
    n_trials: int = 30,
    r_poi: float = 200.0,
    t_run: float = 1000.0,
    n_proc: int = 1,
    margin_hz: float = DEFAULT_TECHNICAL_P95_MARGIN_HZ,
    shiu_dir: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Run L4 sugar->MN9 robustness experiment across connectome-error conditions + thinning sweep."""
    with tempfile.TemporaryDirectory(prefix="l4_shiu_") as tmp:
        tmp_path = Path(tmp)
        if dry_run:
            comp_csv, conn_parquet, empirical_curve = _make_dry_run_inputs(tmp_path)
            seeds = [0]
            sweep_n_seeds = 1
            n_trials = 1
        else:
            if comp_csv is None or conn_parquet is None or curve_json is None:
                raise ValueError("--comp, --conn, and --curve-json are required unless --dry-run is set")
            empirical_curve = json.loads(Path(curve_json).read_text(encoding="utf-8"))

        kept_stim_ids, dropped_stim_ids = filter_stim_ids_for_completeness(
            comp_csv,
            SUGAR_GRN_IDS,
            min_stim_ids=10,
            required_ids=(int(MN9_ID),),
        )
        stim_note = (
            f"v630 IDs renumbered in v783; baseline and perturbed runs use the same {len(kept_stim_ids)}, "
            f"so comparison is internally consistent; absolute MN9 rate not comparable to the {len(SUGAR_GRN_IDS)}-GRN paper value"
        )

        base_circuit, comp_ids, nt_labels_note = _shiu_conn_to_circuit(
            comp_csv, conn_parquet, nt_csv=nt_csv
        )
        edges_weight_lt_5 = int((base_circuit.edges["weight"].to_numpy(dtype=np.float64) < 5.0).sum())
        all_ids = base_circuit.neurons["id"].astype(str).tolist()
        stim_id_set = {str(x) for x in kept_stim_ids}
        non_stim_ids = [nid for nid in all_ids if nid not in stim_id_set]

        def eval_circuit(c: CircuitData, seed: int, tag: str, trials_override: int | None = None) -> dict[str, float]:
            if dry_run:
                return _dry_run_simulate(c, seed)
            pq_path = tmp_path / f"{tag}_s{seed}.parquet"
            _circuit_to_shiu_parquet(c, pq_path, comp_ids)
            spec = ShiuCircuitSpec(comp_csv, pq_path, name=tag)  # type: ignore[arg-type]
            return simulate_shiu_lif(
                spec,
                seed,
                stim_ids=kept_stim_ids,
                r_poi=r_poi,
                t_run=t_run,
                n_run=n_trials if trials_override is None else trials_override,
                n_proc=n_proc,
                shiu_dir=shiu_dir,
                min_stim_ids=10,
                required_ids=(int(MN9_ID),),
            )

        sweep_seeds = [int(s) for s in list(seeds)[: max(1, int(sweep_n_seeds))]]

        # Time 1 real trial first and extrapolate total runtime
        t0 = time.perf_counter()
        _ = eval_circuit(base_circuit, int(seeds[0]), "timing_probe", trials_override=1)
        single_trial_sec = time.perf_counter() - t0
        total_sim_runs = (
            len(seeds)
            + len(CONDITIONS) * len(seeds)
            + len(SWEEP_KEEP_PROBS) * len(sweep_seeds)
        )
        est_total_sec = single_trial_sec * n_trials * total_sim_runs
        print(
            f"Single-trial time: {single_trial_sec:.2f}s | "
            f"Estimated total runtime ({total_sim_runs} runs x {n_trials} trials): ~{est_total_sec:.1f}s",
            flush=True,
        )

        # Paired baseline: run unperturbed circuit once per seed and cache across conditions & sweep
        baseline_by_seed: dict[int, dict[str, float]] = {}
        for s in seeds:
            baseline_by_seed[int(s)] = eval_circuit(base_circuit, int(s), "baseline")

        # Top-50 non-stimulated responders ordered by mean baseline rate across seeds
        mean_base_rates = {
            nid: float(np.mean([baseline_by_seed[int(s)].get(nid, 0.0) for s in seeds]))
            for nid in non_stim_ids
        }
        top50_ids = [
            nid for nid, _ in sorted(mean_base_rates.items(), key=lambda kv: -kv[1])[:50]
        ]

        results: dict[str, Any] = {}
        for cond in CONDITIONS:
            mn9_baseline_rates: list[float] = []
            mn9_rates: list[float] = []
            mn9_diffs: list[float] = []
            top50_seed_rates: list[dict[str, float]] = []
            top50_mean_abs_diff_hz: list[float] = []
            spearman_vs_baseline: list[float | None] = []
            outside_counts: list[int] = []
            per_neuron_diffs: dict[str, list[float]] = {nid: [] for nid in top50_ids}

            for s in seeds:
                si = int(s)
                base_s = baseline_by_seed[si]
                pert_circuit, cond_meta = _apply_condition(base_circuit, cond, si, empirical_curve)
                if "edges_outside_curve_bins" in cond_meta:
                    outside_counts.append(int(cond_meta["edges_outside_curve_bins"]))

                rates_s = eval_circuit(pert_circuit, si, cond)
                mn9_base_s = float(base_s.get(MN9_ID, 0.0))
                mn9_pert_s = float(rates_s.get(MN9_ID, 0.0))
                mn9_baseline_rates.append(mn9_base_s)
                mn9_rates.append(mn9_pert_s)
                mn9_diffs.append(mn9_pert_s - mn9_base_s)

                t50 = {nid: float(rates_s.get(nid, 0.0)) for nid in top50_ids}
                top50_seed_rates.append(t50)
                abs_diffs = [abs(t50[nid] - float(base_s.get(nid, 0.0))) for nid in top50_ids]
                top50_mean_abs_diff_hz.append(float(np.mean(abs_diffs)))
                for nid in top50_ids:
                    per_neuron_diffs[nid].append(t50[nid] - float(base_s.get(nid, 0.0)))

                spearman_vs_baseline.append(_spearman_rates(base_s, rates_s, non_stim_ids))

            if len(seeds) >= 2:
                mn9_verdict = robustness_verdict({"mn9_rate_diff_hz": mn9_diffs}, margin=margin_hz)
                top50_verdict = robustness_verdict(per_neuron_diffs, margin=margin_hz)
                top50_counts = {lbl: 0 for lbl in ("ROBUST", "FRAGILE", "INCONCLUSIVE")}
                for info in top50_verdict["outputs"].values():
                    top50_counts[info["verdict"]] += 1
            else:
                dry_diffs = [per_neuron_diffs[nid][0] for nid in top50_ids]
                mn9_verdict = robustness_verdict({"top50_neuron_diffs_hz": dry_diffs}, margin=margin_hz)
                top50_counts = {"ROBUST": 0, "FRAGILE": 0, "INCONCLUSIVE": len(top50_ids)}

            mn9_verdict["margin_source_note"] = "technical_p95 from v630-vs-v783 comparison (2.2 Hz)"

            results[cond] = {
                "status": "EXPERIMENTAL",
                "seeds": list(seeds),
                "mn9_baseline_rates_hz": mn9_baseline_rates,
                "mn9_rates_hz": mn9_rates,
                "mn9_diffs_hz": mn9_diffs,
                "top50_ids": top50_ids,
                "top50_rates_per_seed": top50_seed_rates,
                "top50_mean_abs_diff_hz": top50_mean_abs_diff_hz,
                "top50_verdict_counts": top50_counts,
                "spearman_vs_baseline": spearman_vs_baseline,
                "edges_outside_curve_bins": outside_counts[0] if outside_counts else 0,
                "verdict": mn9_verdict,
            }

        # Breaking-point sweep: binomial synapse thinning across SWEEP_KEEP_PROBS
        sweep_rows: list[dict[str, Any]] = []
        breaking_point_p: float | None = None
        for keep_p in SWEEP_KEEP_PROBS:
            p_base: list[float] = []
            p_pert: list[float] = []
            p_diff: list[float] = []
            for si in sweep_seeds:
                base_s = baseline_by_seed[si]
                thinned_c = _binomial_synapse_thinning(base_circuit, keep_p, si)
                rates_s = base_s if keep_p >= 1.0 else eval_circuit(thinned_c, si, f"sweep_p{keep_p}")
                b_val = float(base_s.get(MN9_ID, 0.0))
                r_val = float(rates_s.get(MN9_ID, 0.0))
                p_base.append(b_val)
                p_pert.append(r_val)
                p_diff.append(r_val - b_val)
            mean_diff = float(np.mean(p_diff))
            exceeds = abs(mean_diff) > float(margin_hz)
            if exceeds and breaking_point_p is None:
                breaking_point_p = float(keep_p)
            p_verdict = (
                robustness_verdict({"mn9_rate_diff_hz": p_diff}, margin=margin_hz)
                if len(sweep_seeds) >= 2
                else None
            )
            sweep_rows.append(
                {
                    "p": float(keep_p),
                    "mn9_baseline_rates_hz": p_base,
                    "mn9_rates_hz": p_pert,
                    "mn9_diffs_hz": p_diff,
                    "mean_mn9_baseline_hz": float(np.mean(p_base)),
                    "mean_mn9_hz": float(np.mean(p_pert)),
                    "mean_diff_hz": mean_diff,
                    "exceeds_margin": exceeds,
                    "verdict": p_verdict,
                }
            )

        breaking_point_sweep = {
            "status": "EXPERIMENTAL",
            "keep_probs": list(SWEEP_KEEP_PROBS),
            "seeds": sweep_seeds,
            "margin_hz": float(margin_hz),
            "breaking_point_p": breaking_point_p,
            "by_p": sweep_rows,
        }

    mean_baseline_mn9 = float(np.mean([baseline_by_seed[int(s)].get(MN9_ID, 0.0) for s in seeds]))
    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "experiment": "l4_shiu_sugar_mn9_robustness",
        "shiu_pinned_commit": SHIU_PINNED_COMMIT,
        "dry_run": dry_run,
        "r_poi_hz": float(r_poi),
        "n_trials_per_seed": int(n_trials),
        "margin_hz": float(margin_hz),
        "margin_note": "technical_p95 from v630-vs-v783 comparison",
        "curve_mix_note": CURVE_MIX_NOTE,
        "stim_ids_used": kept_stim_ids,
        "stim_ids_used_count": len(kept_stim_ids),
        "stim_ids_dropped": dropped_stim_ids,
        "stim_ids_dropped_count": len(dropped_stim_ids),
        "stim_note": stim_note,
        "spearman_and_top50_exclude_stim_ids": True,
        "n_non_stim_neurons": len(non_stim_ids),
        "nt_labels": nt_labels_note,
        "edges_weight_lt_5": edges_weight_lt_5,
        "status": "EXPERIMENTAL",
        "disclaimer": DISCLAIMER,
        "conditions": results,
        "breaking_point_sweep": breaking_point_sweep,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    rows_html = "\n".join(
        "<tr>"
        f"<td>{html.escape(cond)}</td>"
        f"<td>{html.escape(res['verdict']['verdict'])}</td>"
        f"<td>{float(np.mean(res['mn9_baseline_rates_hz'])):.3f}</td>"
        f"<td>{float(np.mean(res['mn9_rates_hz'])):.3f}</td>"
        f"<td>{float(np.mean(res['top50_mean_abs_diff_hz'])):.3f}</td>"
        f"<td>{res['top50_verdict_counts']}</td>"
        f"<td>{res['verdict']['status']}</td>"
        "</tr>"
        for cond, res in results.items()
    )
    sweep_rows_html = "\n".join(
        "<tr>"
        f"<td>{row['p']:.2f}</td>"
        f"<td>{row['mean_mn9_baseline_hz']:.3f}</td>"
        f"<td>{row['mean_mn9_hz']:.3f}</td>"
        f"<td>{row['mean_diff_hz']:+.3f}</td>"
        f"<td>{'YES' if row['exceeds_margin'] else 'no'}</td>"
        "</tr>"
        for row in sweep_rows
    )
    chart_svg = _render_mn9_bar_chart_svg(mean_baseline_mn9, results, breaking_point_sweep, margin_hz)
    html_doc = (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<title>L4 Shiu Sugar->MN9 Robustness</title>"
        "<style>body{font-family:system-ui,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px}"
        "table{border-collapse:collapse;width:100%;margin-bottom:20px}th,td{border:1px solid #cbd5e1;padding:8px;text-align:left;font-size:14px}</style>"
        "</head><body>"
        "<h1>L4 Shiu (2024) Sugar &rarr; MN9 Robustness Report [EXPERIMENTAL]</h1>"
        f"<p><em>{html.escape(DISCLAIMER)}</em> | Margin: {margin_hz} Hz (technical_p95 v630 vs v783)</p>"
        f"<p><strong>Stimulus IDs:</strong> used {len(kept_stim_ids)}, dropped {len(dropped_stim_ids)} "
        f"({html.escape(', '.join(str(x) for x in dropped_stim_ids))}). {html.escape(stim_note)}</p>"
        f"<p><strong>NT labels:</strong> {html.escape(nt_labels_note)} | "
        f"<strong>Edges with weight &lt; 5 (outside curve bins, kept):</strong> {edges_weight_lt_5} | "
        f"<strong>Top-50 &amp; Spearman exclude stim IDs:</strong> True ({len(non_stim_ids)} neurons)</p>"
        f"<p><strong>Note:</strong> {html.escape(CURVE_MIX_NOTE)}</p>"
        "<h2>MN9 Firing Rate by Condition &amp; Thinning Sweep</h2>"
        f"{chart_svg}"
        "<h2>Perturbation Conditions</h2>"
        "<table><tr><th>Condition</th><th>MN9 Verdict</th><th>MN9 Baseline (Hz)</th><th>MN9 Perturbed (Hz)</th>"
        "<th>Top-50 Mean |Diff| (Hz)</th><th>Top-50 Verdicts</th><th>Status</th></tr>"
        f"{rows_html}</table>"
        f"<h2>Breaking-Point Sweep (Binomial Synapse Thinning, breaking_point_p={breaking_point_p})</h2>"
        "<table><tr><th>Keep p</th><th>MN9 Baseline (Hz)</th><th>MN9 Thinned (Hz)</th>"
        "<th>Mean Diff (Hz)</th><th>Exceeds Margin</th></tr>"
        f"{sweep_rows_html}</table>"
        "</body></html>\n"
    )
    (out_dir / "report.html").write_text(html_doc, encoding="utf-8")
    return payload


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="L4 Shiu sugar->MN9 connectome robustness experiment")
    parser.add_argument("--comp", type=Path, default=None, help="v783 completeness CSV")
    parser.add_argument("--conn", type=Path, default=None, help="v783 connectivity parquet")
    parser.add_argument("--curve-json", type=Path, default=None, help="Empirical survival curve JSON")
    parser.add_argument("--nt-csv", type=Path, default=None, help="Optional NT annotations CSV/TSV (root_id, top_nt)")
    parser.add_argument("--seeds", type=int, default=10, help="Number of seeds per condition (default: 10)")
    parser.add_argument("--sweep-seeds", type=int, default=5, help="Number of seeds per p in breaking-point sweep (default: 5)")
    parser.add_argument("--trials", type=int, default=30, help="Trials per seed (default: 30)")
    parser.add_argument("--r-poi", type=float, default=200.0, help="Poisson rate in Hz (default: 200)")
    parser.add_argument("--t-run", type=float, default=1000.0, help="Trial duration in ms (default: 1000)")
    parser.add_argument("--n-proc", type=int, default=1, help="Brian2 processes per trial (default: 1)")
    parser.add_argument("--margin", type=float, default=DEFAULT_TECHNICAL_P95_MARGIN_HZ, help="TOST margin in Hz (default: 2.2)")
    parser.add_argument("--shiu-dir", type=Path, default=None, help="Optional path to cloned Shiu repo")
    parser.add_argument("--out", required=True, type=Path, help="Output directory")
    parser.add_argument("--dry-run", action="store_true", help="Fast tiny synthetic circuit run (1 seed) for CI")
    args = parser.parse_args(argv)

    run_l4_robustness(
        comp_csv=args.comp,
        conn_parquet=args.conn,
        curve_json=args.curve_json,
        nt_csv=args.nt_csv,
        out_dir=args.out,
        seeds=list(range(args.seeds)),
        sweep_n_seeds=args.sweep_seeds,
        n_trials=args.trials,
        r_poi=args.r_poi,
        t_run=args.t_run,
        n_proc=args.n_proc,
        margin_hz=args.margin,
        shiu_dir=args.shiu_dir,
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
