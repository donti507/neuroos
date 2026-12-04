# NeuroOS Phase 5F — Circuit Discovery Documentation

## 1. REST Endpoints & SDK Methods
- `GET /api/v1/whole-brain/stats` (`sdk.whole_brain_stats()`): Returns `139,255` proofread FAFB v783 neurons, `433` simulation-supported, `138,822` anatomically explorable only, and `79` neuropils.
- `GET /api/v1/whole-brain/neuropils` (`sdk.whole_brain_neuropils()`): Ranked neuropil neuron & presynapse counts.
- `GET /api/v1/whole-brain/neurons` (`sdk.search_whole_brain(q=..., neuropil=..., simulation_supported_only=...)`): Paginated search.
- `GET /api/v1/circuits/{version}/partners/{node_ref}` (`sdk.get_partners(...)`): Upstream/downstream partners sorted by synapse weight.
- `POST /api/v1/circuits/{version}/pathways` (`sdk.find_pathways(...)`): Bounded BFS multi-hop pathway discovery (`1 <= max_hops <= 4`).
- `POST /api/v1/circuits/{version}/subnetwork` (`sdk.extract_subnetwork(...)`): Extracts k-hop induced subnetwork, adjacency matrix, density, and highlights nodes in the 3D WebGL2 renderer.

## 2. Epistemic Guard on Workspace Transfer
- **Anatomically Explorable (`138,822` neurons):** Searchable by `root_id` and `primary_neuropil`; **blocked** from claiming validated dynamical simulation.
- **Simulation Supported (`433` compass neurons):** Eligible for transfer to `NeuroTwin` / `NeuroCausal` with explicit `ESTABLISHED_V2` / `IN_SILICO_CAUSAL` epistemic tags.
