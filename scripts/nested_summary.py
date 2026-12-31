"""Descriptive paired comparisons. No inference across cells."""

import csv
import json
from pathlib import Path

import numpy as np

root = Path("results/nested_v1")
for mode in ("synthetic", "rate"):
    rows = json.loads((root / f"{mode}.json").read_text())["rows"]
    with (root / f"{mode}_comparison.csv").open("w") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            [
                "cell",
                "theta",
                "baseline",
                "coverage_delta",
                "call_saving",
                "paired_decisions",
                "paired_median_difference",
                "gate",
            ]
        )
        for row in rows:
            i = row["cell"]
            with np.load(root / f"{mode}{i}.npz") as raw:
                a = raw["nested"]
                for name in raw.files:
                    if name == "nested":
                        continue
                    b = raw[name]
                    both = (a[:, 0] != 0) & (b[:, 0] != 0)
                    diff = np.mean((a[:, 0] != 0).astype(int) - (b[:, 0] != 0))
                    x, y = [row["methods"][key]["median"] for key in ("nested", name)]
                    saving = 1 - x / y if x and y else None
                    status = "ineligible"
                    if row["methods"][name]["eligible"]:
                        status = "inconclusive"
                        if diff < -0.05 or (saving is not None and saving < 0.25):
                            status = "fail"
                        elif saving is not None:
                            status = "calls_only"
                    writer.writerow(
                        [
                            i,
                            row["theta"],
                            name,
                            diff,
                            saving,
                            both.sum(),
                            np.median(a[both, 2] - b[both, 2]) if both.any() else None,
                            status,
                        ]
                    )
