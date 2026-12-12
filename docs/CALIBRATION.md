# Empirical Connectome Calibration (`mcns` → `fafb`)

> **Status:** `EXPERIMENTAL` — *In-silico result; not biological evidence.*

Generated from `empirical_survival_curve(mcns_circuit, fafb_circuit, mapping=...)` on the Drosophila compass circuit (`empirical_survival_curve` counts an edge as present in `B` if it has `>= 1` synapse, subject to `B`'s archive threshold). Bins with `w_min <= 2 * effective_threshold` are flagged as **threshold-affected**.

To separate neuron-pairing ambiguity from true wiring differences despite dataset naming differences (`mcns` has `32` subtypes vs `fafb` `19` coarser types), cell-type labels from `mcns` are transferred onto `fafb` through the neuron mapping. The `17` unmatched `fafb` neurons (`1,053` incident edges) are placed in the separate `"unmatched"` bucket.

**Interpretation (`EXPERIMENTAL`):**
- **Thresholded (`mcns A >= 5` → `fafb B >= 5`, labeled `cross_individual_upper_bound`):** Neuron-level survival is `49.0%` (`13,347 / 27,246`) vs `70.2%` (`212 / 302`) at the cell-type-pair level. Because `fafb` drops edges with `1–4` synapses, this represents an upper bound on cross-individual edge loss.
- **Unfiltered FlyWire compass (`mcns A >= 5` → `fafb_unfiltered B >= 3`, lowest threshold in archive):** Neuron-level survival is `62.3%` (`16,976 / 27,246`) vs `81.1%` (`245 / 302`) at the cell-type-pair level (`transferred_via_mapping`). Note that `mcns` vs `fafb` also includes male vs female differences in addition to reconstruction differences.

## 1. Neuron-Level Edge Survival (`mcns` → `fafb`, `A >= 5, B >= 5` [`cross_individual_upper_bound`])

"Present in B" means present in `fafb` at `>= 1` synapse (subject to `fafb` archive threshold `>= 5`).

| Synapse Bin | `n_edges_a` | `n_present_b` | Survival | 95% Wilson CI | Threshold-Affected (`<= 2x`) |
| --- | ---: | ---: | ---: | --- | --- |
| `1-2` | 0 | 0 | n/a | n/a | `True` |
| `3-5` | 2246 | 481 | 0.2142 | `[0.1977, 0.2316]` | `True` |
| `6-10` | 8113 | 2658 | 0.3276 | `[0.3175, 0.3379]` | `True` |
| `11-20` | 8367 | 4096 | 0.4895 | `[0.4788, 0.5003]` | `False` |
| `21-40` | 5426 | 3662 | 0.6749 | `[0.6623, 0.6872]` | `False` |
| `>40` | 3094 | 2450 | 0.7919 | `[0.7772, 0.8058]` | `False` |

## 1b. Neuron-Level Edge Survival (`mcns` → `fafb_unfiltered`, `A >= 5, B >= 3` [archive minimum])

"Present in B" means present in `fafb_unfiltered` at `>= 1` synapse (subject to `fafb_unfiltered` archive threshold `>= 3`).

| Synapse Bin | `n_edges_a` | `n_present_b` | Survival | 95% Wilson CI | Threshold-Affected (`<= 2x`) |
| --- | ---: | ---: | ---: | --- | --- |
| `1-2` | 0 | 0 | n/a | n/a | `True` |
| `3-5` | 2246 | 808 | 0.3598 | `[0.3402, 0.3798]` | `True` |
| `6-10` | 8113 | 4055 | 0.4998 | `[0.4889, 0.5107]` | `True` |
| `11-20` | 8367 | 5473 | 0.6541 | `[0.6439, 0.6642]` | `False` |
| `21-40` | 5426 | 4082 | 0.7523 | `[0.7406, 0.7636]` | `False` |
| `>40` | 3094 | 2558 | 0.8268 | `[0.8130, 0.8397]` | `False` |

## 2. Cell-Type-Pair-Level Survival (`(pre_type, post_type)` via Label Transfer)

### 2a. `mcns` (`A >= 5`) → `fafb` (`B >= 5`, `cross_individual_upper_bound`)

| Synapse Bin | `n_pairs_a` | `n_present_b` | Survival | 95% Wilson CI | Threshold-Affected (`<= 2x`) |
| --- | ---: | ---: | ---: | --- | --- |
| `1-2` | 0 | 0 | n/a | n/a | `True` |
| `3-5` | 19 | 3 | 0.1579 | `[0.0552, 0.3757]` | `True` |
| `6-10` | 18 | 3 | 0.1667 | `[0.0584, 0.3922]` | `True` |
| `11-20` | 25 | 6 | 0.2400 | `[0.1150, 0.4343]` | `False` |
| `21-40` | 22 | 12 | 0.5455 | `[0.3466, 0.7308]` | `False` |
| `>40` | 218 | 188 | 0.8624 | `[0.8103, 0.9019]` | `False` |

### 2b. `mcns` (`A >= 5`) → `fafb_unfiltered` (`B >= 3`)

| Synapse Bin | `n_pairs_a` | `n_present_b` | Survival | 95% Wilson CI | Threshold-Affected (`<= 2x`) |
| --- | ---: | ---: | ---: | --- | --- |
| `1-2` | 0 | 0 | n/a | n/a | `True` |
| `3-5` | 19 | 5 | 0.2632 | `[0.1181, 0.4879]` | `True` |
| `6-10` | 18 | 8 | 0.4444 | `[0.2456, 0.6628]` | `True` |
| `11-20` | 25 | 16 | 0.6400 | `[0.4452, 0.7975]` | `False` |
| `21-40` | 22 | 18 | 0.8182 | `[0.6148, 0.9269]` | `False` |
| `>40` | 218 | 198 | 0.9083 | `[0.8625, 0.9398]` | `False` |

## 3. Strong (`>40` Synapses) Type Pairs Missing in `fafb` (30 / 218)

Of the `218` cell-type pairs with summed weight `> 40` in `mcns`, `30` are absent between matched neurons in `fafb`. Pairs flagged `touches_unmatched_B = True` have at least one edge in `fafb` between a matched neuron and one of the `17` unmatched `fafb` neurons (`EPG`, `ER1`, `ER2`, `ER3a_a`, `ER3a_b`, `ER3p_a`, `PEG`) in the same cell-type family pair.

| Pre Type (`mcns`) | Post Type (`mcns`) | `mcns` Weight | Touches Unmatched B Family |
| --- | --- | ---: | --- |
| `ER3a_d` | `ER3m` | 1110 | `True` |
| `ER2_b` | `ER3w_a` | 1025 | `False` |
| `ER3w_a` | `ER2_b` | 731 | `False` |
| `ER2_d` | `ER3w_a` | 635 | `False` |
| `ER3d_b` | `ER3p_b` | 630 | `False` |
| `ER3m` | `ER3a_d` | 446 | `True` |
| `ER3a_c` | `EPG` | 424 | `False` |
| `ER3p_b` | `ER3d_b` | 407 | `False` |
| `ER3w_a` | `ER2_d` | 402 | `False` |
| `ER2_b` | `ER3w_c` | 351 | `False` |
| `ER3w_a` | `ER4m` | 245 | `False` |
| `ER3w_a` | `ER2_a` | 207 | `False` |
| `EPG` | `ER3w_a` | 164 | `False` |
| `ER3a_c` | `ER3a_d` | 143 | `True` |
| `ER5` | `ER3a_d` | 126 | `False` |
| `ER5` | `ER3a_b` | 100 | `False` |
| `ER3w_a` | `ER3d_a` | 96 | `False` |
| `ER2_b` | `ER3w_b` | 94 | `False` |
| `ER5` | `ER4d` | 88 | `False` |
| `ER3w_c` | `ER2_b` | 79 | `False` |
| `ER4m` | `ER4d` | 78 | `False` |
| `ER3a_a` | `ER5` | 77 | `False` |
| `ER3a_d` | `ER5` | 71 | `False` |
| `PEN_b/PEN2` | `ER3w_a` | 67 | `False` |
| `ER2_b` | `ER3d_e` | 59 | `False` |
| `ER5` | `ER3a_a` | 56 | `False` |
| `ER2_b` | `ER3d_a` | 52 | `False` |
| `ER1_a` | `ER3a_c` | 49 | `False` |
| `ER2_d` | `ER3d_a` | 47 | `False` |
| `ER3a_c` | `ER1_a` | 42 | `False` |

