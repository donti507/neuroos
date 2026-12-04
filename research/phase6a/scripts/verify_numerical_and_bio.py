"""Phase 6A Independent Numerical Simulation, Biological Validity & GPU/HPC Verification."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import torch

from neuroos.biophys import SimulationConfig, StimulusSpec, run_biological_simulation
from neuroos.compute import run_gpu_batched_simulation
from neuroos.compute.distributed_ddp import run_torch_distributed_simulation

OUT_DIR = Path("research/phase6a/evidence")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def run_all() -> dict[str, object]:
    # 1. Analytical passive RC membrane convergence (euler vs exp_euler)
    rc_convergence = []
    tau_m, v_rest, r_m, i_ext, dur = 20.0, -65.0, 10.0, 1.0, 40.0
    v_exact_end = v_rest + r_m * i_ext * (1.0 - math.exp(-dur / tau_m))
    for dt in (2.0, 1.0, 0.5, 0.25):
        for solver in ("euler", "exp_euler"):
            res = run_biological_simulation(
                SimulationConfig(
                    n_neurons=1, model_type="lif", solver=solver, dt_ms=dt, duration_ms=dur,
                    weight_scale=0.0, v_thresh_mv=1e6, v_rest_mv=v_rest, tau_m_ms=tau_m, r_m_mohm=r_m,
                    device="cpu", stimulus=StimulusSpec(kind="constant", amplitude=i_ext, start_ms=0.0, end_ms=dur),
                )
            )
            v_sim = float(res["v_traces_mv"][-1][0])
            rc_convergence.append({"dt_ms": dt, "solver": solver, "v_sim_mv": round(v_sim, 6), "v_exact_mv": round(v_exact_end, 6), "abs_err_mv": abs(v_sim - v_exact_end)})

    # 2. Analytical LIF firing rate comparison (t_ref=2.0, I=2.0 nA)
    i_supra = 2.0
    v_th = -50.0
    t_isi_exact = -tau_m * math.log(1.0 - (v_th - v_rest) / (r_m * i_supra))
    f_exact_hz = 1000.0 / (2.0 + t_isi_exact)
    lif_res = run_biological_simulation(
        SimulationConfig(
            n_neurons=1, model_type="lif", solver="exp_euler", dt_ms=0.1, duration_ms=1000.0,
            weight_scale=0.0, v_thresh_mv=v_th, v_rest_mv=v_rest, v_reset_mv=v_rest,
            tau_m_ms=tau_m, r_m_mohm=r_m, t_ref_ms=2.0, device="cpu",
            stimulus=StimulusSpec(kind="constant", amplitude=i_supra, start_ms=0.0, end_ms=1000.0),
        )
    )

    # 3. Stiff Hodgkin-Huxley stability test (dt=0.5 euler must guard/fail; dt=0.025 rk4 must succeed)
    hh_unstable_guarded = False
    try:
        run_biological_simulation(SimulationConfig(n_neurons=1, model_type="hodgkin_huxley", solver="euler", dt_ms=0.5, duration_ms=20.0, device="cpu"))
    except Exception:
        hh_unstable_guarded = True
    hh_rk4 = run_biological_simulation(SimulationConfig(n_neurons=1, model_type="hodgkin_huxley", solver="rk4", dt_ms=0.025, duration_ms=50.0, device="cpu", stimulus=StimulusSpec(kind="constant", amplitude=1.5)))

    # 4. Float32 vs Float64 GPU/CPU check
    r_f32 = run_gpu_batched_simulation(n_neurons=500, batch_size=4, duration_ms=50.0, precision="float32", device="cpu", seed=0)
    r_f64 = run_gpu_batched_simulation(n_neurons=500, batch_size=4, duration_ms=50.0, precision="float64", device="cpu", seed=0)
    f32_f64_max_rate_diff = max(abs(a - b) for a, b in zip(r_f32["batch_mean_rates_hz"], r_f64["batch_mean_rates_hz"]))

    # 5. Repeated-trial RTX 5070 CUDA scaling (cold + 5 warm repeats)
    cuda_bench = []
    if torch.cuda.is_available():
        cold = run_gpu_batched_simulation(n_neurons=1000, batch_size=1, duration_ms=10.0, device="cuda")
        cuda_bench.append({"n_neurons": 1000, "phase": "cold", "wall_ms": cold["wall_ms"], "vram_mb": cold["peak_vram_allocated_mb"]})
        for n in (1000, 10000, 50000, 139255, 250000):
            times = []
            vram = 0.0
            for _ in range(5):
                r = run_gpu_batched_simulation(n_neurons=n, batch_size=1, duration_ms=10.0, device="cuda")
                times.append(r["wall_ms"])
                vram = r["peak_vram_allocated_mb"]
            arr = np.asarray(times, dtype=np.float64)
            cuda_bench.append({
                "n_neurons": n, "phase": "warm_5_repeats",
                "median_ms": round(float(np.median(arr)), 3),
                "mean_ms": round(float(np.mean(arr)), 3),
                "std_ms": round(float(np.std(arr)), 3),
                "vram_mb": vram,
            })

    # 6. PyTorch gloo distributed verification
    ddp = run_torch_distributed_simulation(n_neurons=80, world_size=2, duration_ms=30.0, seed=0)

    out = {
        "rc_convergence": rc_convergence,
        "lif_analytical_hz": round(f_exact_hz, 4),
        "lif_sim_hz": lif_res["mean_firing_rate_hz"],
        "lif_rel_err": round(abs(lif_res["mean_firing_rate_hz"] - f_exact_hz) / f_exact_hz, 4),
        "hh_unstable_guarded": hh_unstable_guarded,
        "hh_rk4_mean_hz": hh_rk4["mean_firing_rate_hz"],
        "f32_vs_f64_max_rate_diff_hz": round(f32_f64_max_rate_diff, 4),
        "cuda_scaling": cuda_bench,
        "ddp_gloo_exact_equivalence": ddp["exact_equivalence"],
    }
    (OUT_DIR / "numerical_bio_gpu_audit.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    run_all()
