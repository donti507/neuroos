"""NeuroReproduce: Provenance manifests, reference parity checks, and immutability guards."""

from __future__ import annotations

import importlib.metadata
import json
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np

from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.core.contracts import EpistemicStatus, ProvenanceManifest
from neuroos.twin.simulator import simulate_hold, transplant_params


def current_git_sha(repo_root: str | Path) -> str:
    """Return short git SHA if available, else 'uncommitted'."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(repo_root),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or "uncommitted"
    except Exception:
        return "uncommitted"


def _is_git_dirty(repo_root: str | Path) -> bool:
    try:
        out = subprocess.check_output(
            ["git", "status", "--porcelain"],
            cwd=str(repo_root),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return bool(out)
    except Exception:
        return False


def _package_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for pkg in ("numpy", "scipy", "pandas", "torch", "ripser"):
        try:
            versions[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            pass
    return versions


def _json_default(obj: Any) -> Any:
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, EpistemicStatus):
        return obj.value
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def create_manifest(
    run_id: str,
    module: str,
    epistemic_status: EpistemicStatus,
    inputs: dict[str, str],
    seeds: dict[str, int],
    hyperparameters: dict[str, Any],
    metrics: dict[str, Any],
    repo_root: str | Path = ".",
) -> ProvenanceManifest:
    """Create an immutable ProvenanceManifest for any NeuroOS run."""
    return ProvenanceManifest(
        run_id=run_id,
        module=module,
        epistemic_status=epistemic_status,
        git_sha=current_git_sha(repo_root),
        inputs=inputs,
        seeds=seeds,
        hyperparameters=hyperparameters,
        metrics=metrics,
        git_dirty=_is_git_dirty(repo_root),
        python_version=sys.version.split()[0],
        platform=platform.platform(),
        package_versions=_package_versions(),
    )


def save_manifest(manifest: ProvenanceManifest, path: str | Path) -> Path:
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest.to_dict(), indent=2, default=_json_default), encoding="utf-8")
    return out_path


class ParityError(RuntimeError):
    """Raised when one or more ConnectomeTwin reference parity cases fail."""


def verify_reference_parity(
    adapter: ChessFlyZipAdapter,
    tolerance_deg: float = 0.05,
    raise_on_failure: bool = True,
) -> dict[str, Any]:
    """Verify NeuroTwin simulator reproduces ConnectomeTwin's 46 reference.json cases within +-0.05 deg."""
    ref = adapter.load_connectometwin_reference()
    theta = np.array(ref["theta"], dtype=np.float64)
    maps = json.loads(adapter.verify_connectometwin_file("maps.json").read_text(encoding="utf-8"))

    records: list[dict[str, Any]] = []

    def _from_ct_json(v: str, net_label: str):
        d = adapter.load_connectometwin_json(v)
        n = len(d["neurons"])
        W = np.zeros((n, n), dtype=np.float64)
        e = d["edges"]
        W[e["pre"], e["post"]] = e["w"]
        fam = np.array([neuron["family"] for neuron in d["neurons"]])
        masks = {p: np.char.startswith(fam, p).astype(np.float64) for p in ("ER", "PEN", "EPG")}
        nd = d["nets"][net_label]
        from neuroos.core.contracts import CircuitParams
        p = CircuitParams(
            source_version=v,
            gain_type="neuron",
            seed=0,
            noise_level=0.0 if net_label == "clean" else 0.5,
            g=np.array(nd["g"], dtype=np.float64),
            Wc=np.array(nd["Wc"], dtype=np.float64),
            bc=np.array(nd["bc"], dtype=np.float64),
            bv=np.array(nd["bv"], dtype=np.float64),
            R=np.array(nd["R"], dtype=np.float64),
            r=np.array(nd["r"], dtype=np.float64),
            epistemic_tag=EpistemicStatus.ESTABLISHED_V2,
        )
        return W, masks, p

    for key, val in ref["own"].items():
        v, lab = key.split("|")
        W, masks, p = _from_ct_json(v, lab)
        res = simulate_hold(W, masks, p, theta, steps=40)
        diff = abs(res.error_40 - float(val["error"]))
        ok = bool(np.isfinite(diff) and diff <= tolerance_deg)
        rec: dict[str, Any] = {
            "kind": "own",
            "key": key,
            "got_deg": float(res.error_40),
            "expected_deg": float(val["error"]),
            "diff_deg": float(diff),
            "passed": ok,
        }
        if "bump_lost" in val:
            from neuroos.twin.simulator import bump_lost_vs_settled_ring, settle_ring

            ring, _, _ = settle_ring(W, masks, p, n_headings=len(theta))
            bl_mask = bump_lost_vs_settled_ring(ring, W, masks, p, horizon=40)
            got_bl = float(bl_mask.mean())
            exp_bl = float(val["bump_lost"])
            bl_ok = bool(np.isfinite(got_bl) and abs(got_bl - exp_bl) <= 1e-6)
            ok = bool(ok and bl_ok)
            rec["got_bump_lost"] = got_bl
            rec["expected_bump_lost"] = exp_bl
            rec["bump_lost_passed"] = bl_ok
            rec["passed"] = ok
        records.append(rec)

    for key, expected in ref["scale"].items():
        v, lab, sc_s = key.split("|")
        W, masks, p = _from_ct_json(v, lab)
        res = simulate_hold(W, masks, p, theta, steps=40, scale=float(sc_s))
        diff = abs(res.error_40 - float(expected))
        ok = bool(np.isfinite(diff) and diff <= tolerance_deg)
        records.append({
            "kind": "scale",
            "key": key,
            "got_deg": float(res.error_40),
            "expected_deg": float(expected),
            "diff_deg": float(diff),
            "passed": ok,
        })

    for key, expected in ref["transplant"].items():
        pair, lab = key.split("|")
        src, tgt = pair.split("__")
        _, _, p_src = _from_ct_json(src, lab)
        W_tgt, masks_tgt, _ = _from_ct_json(tgt, lab)
        moved = transplant_params(p_src, np.array(maps[pair], dtype=np.int64))
        res = simulate_hold(W_tgt, masks_tgt, moved, theta, steps=40)
        diff = abs(res.error_40 - float(expected))
        ok = bool(np.isfinite(diff) and diff <= tolerance_deg)
        records.append({
            "kind": "transplant",
            "key": key,
            "got_deg": float(res.error_40),
            "expected_deg": float(expected),
            "diff_deg": float(diff),
            "passed": ok,
        })

    bl_records: list[dict[str, Any]] = []
    bl_file = adapter.references_dir / "bump_loss_cases.json"
    bump_loss_status = "SKIPPED: bump_loss_cases.json not present"
    bump_loss_passed: bool | None = None
    if bl_file.is_file():
        if adapter.zip_path.is_file() and adapter.params_path.is_file():
            from neuroos.twin.simulator import bump_lost_vs_settled_ring, settle_ring

            bl_cases = json.loads(bl_file.read_text(encoding="utf-8"))
            for case in bl_cases:
                v = str(case["version"])
                noise = float(case["noise_level"])
                sc = float(case["scale"])
                seed = int(case.get("seed", 0))
                horizon = int(case.get("steps", 200))
                n_h = int(case.get("n_headings", 64))
                exp_bl = float(case["expected_bump_lost"])
                g = adapter.load_graph(v)
                p = adapter.load_stage4d_params(v, seed=seed, noise_level=noise)
                masks = g.family_masks()
                W_unpert = g.signed_normalized_matrix() * np.exp(p.g)[:, None]
                ring, _, _ = settle_ring(W_unpert, masks, p, n_headings=n_h)
                got_bl = float(bump_lost_vs_settled_ring(ring, W_unpert * sc, masks, p, horizon=horizon).mean())
                bl_ok = bool(np.isfinite(got_bl) and abs(got_bl - exp_bl) <= 1e-3)
                bl_records.append({
                    "kind": "bump_loss",
                    "key": f"{v}|noise={noise}|scale={sc}|seed={seed}",
                    "got_bump_lost": got_bl,
                    "expected_bump_lost": exp_bl,
                    "diff_deg": 0.0,
                    "passed": bl_ok,
                })
            bump_loss_passed = all(r["passed"] for r in bl_records) and len(bl_records) > 0
            bump_loss_status = "OK" if bump_loss_passed else "FAILED"
        else:
            missing = [str(p) for p in (adapter.zip_path, adapter.params_path) if not p.is_file()]
            bump_loss_status = f"SKIPPED: missing Stage 4d archive ({', '.join(missing)})"
            bump_loss_passed = None

    failures = [r for r in (records + bl_records) if not r["passed"]]
    max_diff = max((r["diff_deg"] for r in records), default=0.0)
    passed = len(failures) == 0 and len(records) > 0
    if not passed and raise_on_failure:
        raise ParityError(f"{len(failures)}/{len(records) + len(bl_records)} reference parity cases failed (tol={tolerance_deg} deg): {failures[:3]}")
    return {
        "cases_checked": len(records),
        "bump_loss_cases_checked": len(bl_records),
        "bump_loss_passed": bump_loss_passed,
        "bump_loss_status": bump_loss_status,
        "max_abs_diff_deg": float(max_diff),
        "passed": passed,
        "failures": failures,
        "records": records,
        "bump_loss_records": bl_records,
    }
