# Comparative Connectomics Validation Report (Phase 5I Track H)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`comparative.py`](file:///e:/NeuroOS/src/neuroos/multispecies/comparative.py)  
**Functions:** `compute_network_metrics`, `compare_connectomes`

## 1. Cross-Reconstruction Drosophila Validation (`13_cross_reconstruction_drosophila.ipynb`)

Executed against the 4 genuine local Drosophila central-complex reconstructions:

| Dataset | Neurons | Chemical Edges | Reciprocity | 2-Reciprocal Motifs | 3-FFL Motifs | 3-Feedback Cycles |
| --- | --- | --- | --- | --- | --- | --- |
| `fafb` | `433` | `16,741` | `0.5404` | `4,523` | `319,081` | `76,362` |
| `mcns` | `434` | `27,246` | `0.5426` | `7,392` | `875,495` | `201,497` |
| `hemibrain` | `409` | `28,942` | `0.5375` | `7,778` | `1,041,342` | `237,785` |
| `banc` | `419` | `15,440` | `0.5554` | `4,288` | `278,968` | `70,266` |

## 2. Controls, Normalization & Modality Guards

- **Size-Normalized Metrics:** `motifs_per_100_neurons`, `density`, `sparsity`, `degree_gini`, `flow_hierarchy`, and `small_world_sigma_vs_er` (against Erdős–Rényi null controls).
- **Resilience:** Measures largest connected component retention after 20% targeted hub removal vs. 20% random node failure.
- **Modality Gate:** `compare_connectomes` raises `ValueError` when comparing incompatible modalities (e.g., `microscopic_synaptic` vs. `mesoscopic_anatomical`, verified in `tests/test_phase5i_multispecies.py`).
- **Coverage Warnings:** Emits `COVERAGE_BIAS_WARNING` and `SIZE_SCALING_WARNING` whenever `completeness_fraction` or network sizes diverge.
