"""Non-vendored adapter for Shiu et al. (2024) whole-brain LIF model (Brian2)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd

SHIU_REPO_URL = "https://github.com/philshiu/Drosophila_brain_model.git"
SHIU_PINNED_COMMIT = "91bdd1e7dcf193f3e7ca5a8933497fcef63b7960"
DEFAULT_SHIU_DIR = Path.home() / ".neuroos" / "references" / "shiu"


@dataclass(frozen=True)
class ShiuCircuitSpec:
    """Inputs defining a FlyWire connectome snapshot for the Shiu LIF model."""

    completeness_csv: Path
    connectivity_parquet: Path
    name: str = "shiu_circuit"


def fetch_shiu(
    dest: str | Path | None = None,
    *,
    commit: str = SHIU_PINNED_COMMIT,
    repo_url: str = SHIU_REPO_URL,
) -> Path:
    """Clone philshiu/Drosophila_brain_model at the pinned commit without vendoring it."""
    target = Path(dest).expanduser() if dest is not None else DEFAULT_SHIU_DIR
    target.parent.mkdir(parents=True, exist_ok=True)
    if not (target / ".git").exists():
        subprocess.run(["git", "init", str(target)], check=True)
        subprocess.run(["git", "-C", str(target), "remote", "add", "origin", repo_url], check=True)
    subprocess.run(["git", "-C", str(target), "fetch", "--depth", "1", "origin", commit], check=True)
    subprocess.run(
        ["git", "-c", "advice.detachedHead=false", "-C", str(target), "checkout", "FETCH_HEAD"],
        check=True,
    )
    return target


def resolve_shiu_dir(shiu_dir: str | Path | None = None) -> Path:
    """Locate the cloned Shiu repository or raise FileNotFoundError."""
    if shiu_dir is not None:
        p = Path(shiu_dir).expanduser()
    elif os.environ.get("NEUROOS_SHIU_DIR"):
        p = Path(os.environ["NEUROOS_SHIU_DIR"]).expanduser()
    else:
        p = DEFAULT_SHIU_DIR
    if not p.exists():
        raise FileNotFoundError(
            f"Shiu model repository not found at {p}. Run: neuroos fetch-shiu"
        )
    return p


def load_stimulus_ids(stim_path: str | Path) -> list[int]:
    """Load integer neuron IDs from a text file (one per line or comma-separated)."""
    p = Path(stim_path)
    if not p.exists():
        raise FileNotFoundError(f"Stimulus IDs file not found: {p}")
    ids: list[int] = []
    for raw_line in p.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        for token in line.replace(",", " ").split():
            ids.append(int(token))
    if not ids:
        raise ValueError(f"No stimulus neuron IDs found in {p}")
    return ids


def _ensure_brian2() -> None:
    try:
        import brian2  # type: ignore[import-not-found]  # noqa: F401
    except ImportError as exc:
        raise ImportError(
            "brian2 is required for Shiu LIF simulation. Install with: pip install neuroos[lif]"
        ) from exc


_SUBPROCESS_TRIAL_SCRIPT = """
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
shiu_dir = Path(cfg["shiu_dir"])
for candidate in (shiu_dir / "code" / "paper-phil-drosophila", shiu_dir / "code", shiu_dir):
    if candidate.exists():
        sys.path.insert(0, str(candidate))

import brian2 as b2
from brian2 import Hz, ms
b2.prefs.codegen.target = "numpy"
np.random.seed(int(cfg["seed"]))
b2.seed(int(cfg["seed"]))

from model import default_params, run_exp  # type: ignore[import-not-found]

params = dict(default_params)
params["n_run"] = 1
params["t_run"] = float(cfg["t_run"]) * ms
params["r_poi"] = float(cfg["r_poi"]) * Hz

out_dir = Path(cfg["trial_out_dir"])
out_dir.mkdir(parents=True, exist_ok=True)
run_exp(
    exp_name=cfg["exp_name"],
    neu_exc=[int(x) for x in cfg["stim_ids"]],
    path_res=str(out_dir) + "/",
    path_comp=str(cfg["completeness_csv"]),
    path_con=str(cfg["connectivity_parquet"]),
    params=params,
    n_proc=1,
    force_overwrite=True,
)

parquet_files = sorted(out_dir.glob("*.parquet"))
if not parquet_files:
    raise FileNotFoundError(f"No parquet output produced by Shiu run_exp in {out_dir}")

df = pd.read_parquet(parquet_files[0])
comp_raw = pd.read_csv(cfg["completeness_csv"])
if "flywire_id" in comp_raw.columns:
    all_ids = comp_raw["flywire_id"].astype(str).tolist()
else:
    comp_idx = pd.read_csv(cfg["completeness_csv"], index_col=0)
    all_ids = [str(idx) for idx in comp_idx.index.tolist()]
rates = {nid: 0.0 for nid in all_ids}

t_sec = float(cfg["t_run"]) / 1000.0
if not df.empty:
    id_col = "flywire_id" if "flywire_id" in df.columns else df.columns[0]
    counts = df[id_col].astype(str).value_counts()
    for nid, cnt in counts.items():
        rates[str(nid)] = float(cnt) / t_sec

Path(cfg["result_json"]).write_text(json.dumps(rates), encoding="utf-8")
"""


def _completeness_ids(completeness_csv: Path) -> set[int]:
    if not completeness_csv.exists():
        raise FileNotFoundError(f"Completeness CSV not found: {completeness_csv}")
    comp_raw = pd.read_csv(completeness_csv)
    if "flywire_id" in comp_raw.columns:
        raw_vals = comp_raw["flywire_id"].tolist()
    else:
        comp_idx = pd.read_csv(completeness_csv, index_col=0)
        raw_vals = comp_idx.index.tolist()
    out: set[int] = set()
    for v in raw_vals:
        try:
            out.add(int(v))
        except (TypeError, ValueError):
            continue
    return out


def filter_stim_ids_for_completeness(
    completeness_csv: str | Path,
    stim_ids: Sequence[int],
    *,
    min_stim_ids: int = 10,
    required_ids: Sequence[int] | None = None,
) -> tuple[list[int], list[int]]:
    """Filter stim_ids to IDs present in completeness CSV, validating required IDs and min count."""
    import logging

    comp_path = Path(completeness_csv)
    present = _completeness_ids(comp_path)

    for req in required_ids or ():
        if int(req) not in present:
            raise ValueError(
                f"Required neuron ID {int(req)} is not present in completeness CSV {comp_path}"
            )

    kept = [int(x) for x in stim_ids if int(x) in present]
    dropped = [int(x) for x in stim_ids if int(x) not in present]

    logging.getLogger(__name__).info(
        "Shiu stim_ids filtered against %s: kept=%d, dropped=%d",
        comp_path.name,
        len(kept),
        len(dropped),
    )
    if dropped:
        print(
            f"Filtered stim_ids against {comp_path.name}: kept {len(kept)}, dropped {len(dropped)} missing IDs.",
            flush=True,
        )

    if len(kept) < min_stim_ids:
        raise ValueError(
            f"Only {len(kept)} stim_ids remain after filtering against {comp_path} "
            f"(minimum required: {min_stim_ids}; dropped: {len(dropped)})"
        )
    return kept, dropped


def _run_trial_subprocess(cfg_path: Path, res_path: Path) -> dict[str, float]:
    subprocess.run(
        [sys.executable, "-c", _SUBPROCESS_TRIAL_SCRIPT, str(cfg_path)],
        check=True,
    )
    return json.loads(res_path.read_text(encoding="utf-8"))


def simulate_shiu_lif(
    circuit: ShiuCircuitSpec,
    seed: int,
    *,
    stim_ids: Sequence[int],
    r_poi: float = 150.0,
    t_run: float = 1000.0,
    n_run: int = 1,
    n_proc: int = 1,
    shiu_dir: str | Path | None = None,
    min_stim_ids: int = 10,
    required_ids: Sequence[int] | None = None,
) -> dict[str, float]:
    """Run Shiu et al. (2024) Brian2 LIF trials in parallel fresh subprocesses (avoids memory growth)."""
    from concurrent.futures import ThreadPoolExecutor

    comp_path = Path(circuit.completeness_csv)
    conn_path = Path(circuit.connectivity_parquet)
    if not comp_path.exists():
        raise FileNotFoundError(f"Completeness CSV not found: {comp_path}")
    if not conn_path.exists():
        raise FileNotFoundError(f"Connectivity parquet not found: {conn_path}")
    if not stim_ids:
        raise ValueError("stim_ids must be non-empty")
    if r_poi < 0.0:
        raise ValueError(f"r_poi must be >= 0, got {r_poi!r}")
    if t_run <= 0.0:
        raise ValueError(f"t_run must be > 0, got {t_run!r}")
    if n_run < 1 or n_proc < 1:
        raise ValueError("n_run and n_proc must be >= 1")

    kept_stim_ids, _ = filter_stim_ids_for_completeness(
        comp_path,
        stim_ids,
        min_stim_ids=min_stim_ids,
        required_ids=required_ids,
    )

    _ensure_brian2()
    repo_dir = resolve_shiu_dir(shiu_dir)

    acc: dict[str, list[float]] = {}
    with tempfile.TemporaryDirectory(prefix="neuroos_shiu_") as tmp:
        tmp_path = Path(tmp)
        jobs: list[tuple[Path, Path]] = []
        for rep in range(n_run):
            trial_seed = int(seed) * 1000 + rep
            trial_out = tmp_path / f"trial_{rep}"
            cfg_path = tmp_path / f"cfg_{rep}.json"
            res_path = tmp_path / f"res_{rep}.json"
            cfg_path.write_text(
                json.dumps(
                    {
                        "shiu_dir": str(repo_dir),
                        "exp_name": f"{circuit.name}_s{trial_seed}",
                        "stim_ids": kept_stim_ids,
                        "trial_out_dir": str(trial_out),
                        "completeness_csv": str(comp_path),
                        "connectivity_parquet": str(conn_path),
                        "t_run": float(t_run),
                        "r_poi": float(r_poi),
                        "n_proc": 1,
                        "seed": trial_seed,
                        "result_json": str(res_path),
                    }
                ),
                encoding="utf-8",
            )
            jobs.append((cfg_path, res_path))

        max_workers = min(int(n_proc), len(jobs))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(_run_trial_subprocess, cfg_p, res_p) for cfg_p, res_p in jobs]
            for fut in futures:
                rates = fut.result()
                for nid, rate in rates.items():
                    acc.setdefault(str(nid), []).append(float(rate))

    return {nid: float(np.mean(vals)) for nid, vals in acc.items()}
