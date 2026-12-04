# NeuroOS Phase 5F — Whole-Brain Data Architecture

## 1. Storage & Indexing Layer (`src/neuroos/whole_brain/store.py`)
- **Source Data (`Zenodo 10676866`, CC BY 4.0):**
  - `proofread_root_ids_783.npy` (`1.11 MB` / `1,114,168` bytes): `139,255` proofread FlyWire FAFB v783 neuron root IDs (`uint64`).
  - `per_neuron_neuropil_count_pre_783.feather` (`16.07 MB` / `16,853,770` bytes): `2,781,037` `(pre_pt_root_id, neuropil, count)` presynaptic records.
- **SQLite Whole-Brain Index (`data/whole_brain/fafb_783/wb_index.db`, `13.68 MB`):**
  - Built once in `21.28 s` from raw `.npy` + `.feather` + `fafb.json` compass annotations; subsequent cold opens take `44.28 ms`.
  - Indexed by `primary_neuropil`, `cell_type`, and `simulation_supported` (`433` compass neurons vs `138,822` anatomically explorable neurons across `79` indexed neuropils).
  - Paginated queries (`limit` + `offset`) avoid loading all 2.78M rows into memory.

## 2. Sparse Connectivity Engine (`src/neuroos/whole_brain/circuit.py`)
- Uses `scipy.sparse.csr_matrix` and `csc_matrix` over `ConnectomeGraph.adjacency` for `O(nnz_row)` upstream/downstream partner lookup, bounded BFS multi-hop pathway search (`max_hops <= 4`), and subnetwork extraction.

## 3. Multi-GB Upstream Assets (On-Demand / Not Bundled)
- `sk_lod1_783_healed_ds2.parquet` (`5,355,543,468` bytes, Zenodo `10877326`) and `flywire_synapses_783.feather` (`9,492,998,242` bytes, Zenodo `10676866`) are cataloged with exact URLs and sizes rather than pre-bundled.
