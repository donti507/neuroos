# Empirical Connectome Calibration (`mcns` → `fafb`)

> **Status:** `EXPERIMENTAL` — *In-silico result; not biological evidence.*

Generated from `empirical_survival_curve(mcns_circuit, fafb_circuit, mapping=...)` on the Drosophila compass circuit (`thresholds: A >= 5.0, B >= 5.0`, `effective_threshold = 5.0`). Bins with `w_min <= 2 * effective_threshold` (`<= 10` synapses) are flagged as **threshold-affected**.

To separate neuron-pairing ambiguity from true wiring differences despite dataset naming differences (`mcns` has `32` subtypes vs `fafb` `19` coarser types), cell-type labels from `mcns` are transferred onto `fafb` through the neuron mapping. The `17` unmatched `fafb` neurons (`1,053` incident edges) are placed in the separate `"unmatched"` bucket.

**Interpretation (`EXPERIMENTAL`):** Neuron-level survival is `49.0%` (`13,347 / 27,246`) vs `70.2%` (`212 / 302`) at the cell-type-pair level (`transferred_via_mapping`, `thresholds A >= 5, B >= 5`); note that `mcns` vs `fafb` also includes male vs female differences in addition to reconstruction differences.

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

## 2. Cell-Type-Pair-Level Survival (`(pre_type, post_type)` via Label Transfer)

| Synapse Bin | `n_pairs_a` | `n_present_b` | Survival | 95% Wilson CI | Threshold-Affected (`<= 2x`) |
| --- | ---: | ---: | ---: | --- | --- |
| `1-2` | 0 | 0 | n/a | n/a | `True` |
| `3-5` | 19 | 3 | 0.1579 | `[0.0552, 0.3757]` | `True` |
| `6-10` | 18 | 3 | 0.1667 | `[0.0584, 0.3922]` | `True` |
| `11-20` | 25 | 6 | 0.2400 | `[0.1150, 0.4343]` | `False` |
| `21-40` | 22 | 12 | 0.5455 | `[0.3466, 0.7308]` | `False` |
| `>40` | 218 | 188 | 0.8624 | `[0.8103, 0.9019]` | `False` |
