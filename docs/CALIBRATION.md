# Empirical Connectome Calibration (`mcns` → `fafb`)

> **Status:** `EXPERIMENTAL` — *In-silico result; not biological evidence.*

Generated from `empirical_survival_curve(mcns_circuit, fafb_circuit, mapping=...)` on the Drosophila compass circuit (`thresholds: A >= 5.0, B >= 5.0`, `effective_threshold = 5.0`). Bins with `w_min <= 2 * effective_threshold` (`<= 10` synapses) are flagged as **threshold-affected**.

**Interpretation (`EXPERIMENTAL`):** Neuron-level survival is `49.0%` (`13,347 / 27,246`) vs `22.8%` (`69 / 302`) at the cell-type-pair level (`thresholds A >= 5, B >= 5`); note that `mcns` vs `fafb` also includes male vs female biological differences (and dataset-specific cell-type sub-naming) in addition to reconstruction differences.

## 1. Neuron-Level Edge Survival (`mcns` → `fafb`)

"Present in B" means present in `fafb` at any available weight (`> 0`, subject to `fafb` threshold `>= 5`).

| Synapse Bin | `n_edges_a` | `n_present_b` | Survival | 95% Wilson CI | Threshold-Affected (`<= 2x`) |
| --- | ---: | ---: | ---: | --- | --- |
| `1-2` | 0 | 0 | n/a | n/a | `True` |
| `3-5` | 2246 | 481 | 0.2142 | `[0.1977, 0.2316]` | `True` |
| `6-10` | 8113 | 2658 | 0.3276 | `[0.3175, 0.3379]` | `True` |
| `11-20` | 8367 | 4096 | 0.4895 | `[0.4788, 0.5003]` | `False` |
| `21-40` | 5426 | 3662 | 0.6749 | `[0.6623, 0.6872]` | `False` |
| `>40` | 3094 | 2450 | 0.7919 | `[0.7772, 0.8058]` | `False` |

## 2. Cell-Type-Pair-Level Survival (`(pre_type, post_type)` Summed Weights)

Aggregates total edge weight per `(pre_type, post_type)` in `mcns` and `fafb` to separate within-type neuron-pairing ambiguity from cell-type-level wiring differences.

| Synapse Bin | `n_pairs_a` | `n_present_b` | Survival | 95% Wilson CI | Threshold-Affected (`<= 2x`) |
| --- | ---: | ---: | ---: | --- | --- |
| `1-2` | 0 | 0 | n/a | n/a | `True` |
| `3-5` | 19 | 0 | 0.0000 | `[0.0000, 0.1682]` | `True` |
| `6-10` | 18 | 0 | 0.0000 | `[0.0000, 0.1759]` | `True` |
| `11-20` | 25 | 0 | 0.0000 | `[0.0000, 0.1332]` | `False` |
| `21-40` | 22 | 3 | 0.1364 | `[0.0475, 0.3333]` | `False` |
| `>40` | 218 | 66 | 0.3028 | `[0.2456, 0.3667]` | `False` |
