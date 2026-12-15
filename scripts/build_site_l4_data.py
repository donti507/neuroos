"""Generate the demo L4 data from pinned, committed experimental reports."""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site/data/l4_results.json"
RUNS = {
    "plain": "2026-12-13_full_sweep_and_old_conditions",
    "rescaled": "2026-12-14_rescaled_sweep",
    "conditions": "2026-12-15_conditions_corrected",
    "replication": "2026-12-15_nt_scan_replication",
}
SOURCES = {k: f"results/l4_shiu/{v}/report.json" for k, v in RUNS.items()}


def load(key):
    report = json.loads((ROOT / SOURCES[key]).read_text(encoding="utf-8"))
    if report.get("dry_run") is not False or report.get("status") != "EXPERIMENTAL":
        raise ValueError(f"Unexpected report status: {key}")
    return report


def rounded(value):
    value = round(value, 6)
    return int(value) if value == int(value) else value


def summary(diffs):
    return {
        "mean_change_hz": rounded(statistics.fmean(diffs)),
        "sd_change_hz": rounded(statistics.stdev(diffs) if len(diffs) > 1 else 0),
        "seeds": len(diffs),
    }


def sweep(rows):
    return sorted([
        {"p": rounded(b["p"]), "mean_mn9_hz": rounded(b["mean_mn9_hz"]),
         **summary(b["mn9_diffs_hz"])}
        for b in rows
    ], key=lambda b: b["p"])


def build():
    plain, rescaled, corrected, replication = (load(k) for k in RUNS)
    # The December 13 conditions are superseded; ONLY its plain sweep is valid.
    conditions = []
    for condition in ("cross_individual_upper_bound", "transmitter_sign_flip", "combined"):
        v = corrected["conditions"][condition]
        d = v["mn9_diffs_hz"]
        conditions.append({"condition": condition, **summary(d),
                           "seeds_lower": sum(x < 0 for x in d),
                           "verdict": v["verdict"]["verdict"]})
    scan = replication["nt_scan"]
    rows = []
    for n in scan["neurons"]:
        d = n["mn9_diffs_hz"]
        if len(d) != len(scan["seeds"]):
            raise ValueError("Replication seed count mismatch")
        rows.append({
            "neuron_id": str(n["neuron_id"]), "cell_type": n["cell_type"],
            "top_nt": n["top_nt"], "top_nt_conf": rounded(n["top_nt_conf"]),
            "known_nt": n["known_nt"], **{k: v for k, v in summary(d).items() if k != "seeds"},
            "percent_change": rounded(100 * statistics.fmean(d) / n["mn9_baseline_hz"]),
            "seeds": len(d), "seed_ids": scan["seeds"],
            "all_same_direction": all(x > 0 for x in d) or all(x < 0 for x in d),
        })
    return {
        "status": "EXPERIMENTAL", "sources": SOURCES,
        "sweep": {
            "plain": sweep(plain["breaking_point_sweep"]["by_p"]),
            "rescaled": sweep(rescaled["rescaled_thinning_sweep"]["by_p"]),
        },
        "conditions": conditions, "nt_scan": {"replication": rows},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = json.dumps(build(), ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            parser.exit(1, "site/data/l4_results.json is stale; run scripts/build_site_l4_data.py\n")
    else:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
