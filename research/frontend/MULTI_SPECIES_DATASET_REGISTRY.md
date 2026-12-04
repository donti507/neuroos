# Multi-Species Dataset Registry (Phase 5I Tracks C–G)

**Epistemic Status:** `ESTABLISHED_V2` (Drosophila 433-neuron parity) / `EXPLORATORY` (Multi-Species Registry)  
**Module:** [`registry.py`](file:///e:/NeuroOS/src/neuroos/multispecies/registry.py)  
**Endpoint:** `GET /api/v1/multispecies/datasets`

## Registered Datasets

| Dataset ID | Species | Specimen / Version | Modality | Coordinate Space (Units) | Local Status |
| --- | --- | --- | --- | --- | --- |
| `fafb` | *Drosophila melanogaster* | `FAFB_female_adult` / `v783` | `microscopic_synaptic` | `FAFB14` (`nm`) | Verified local (433 CX + 139,255 wb_index) |
| `mcns` | *Drosophila melanogaster* | `MaleCNS_male_adult` / `v1.0` | `microscopic_synaptic` | `MaleCNS_native` (`nm`) | Verified local (434 CX; no skeletons) |
| `hemibrain` | *Drosophila melanogaster* | `Hemibrain_female_adult` / `v1.2.1` | `microscopic_synaptic` | `JRC2018F_hemibrain` (`nm`) | Verified local (409 CX; no skeletons) |
| `banc` | *Drosophila melanogaster* | `BANC_female_adult` / `v888` | `microscopic_synaptic` | `BANC_native` (`nm`) | Verified local (419 CX; no skeletons) |
| `celegans_cook2019_hermaphrodite` | *Caenorhabditis elegans* | `N2_adult_hermaphrodite_Cook2019` | `microscopic_synaptic` | `WormAtlas_AP_DV_LR` (`um`) | Adapter ready; external files uncached |
| `celegans_cook2019_male` | *Caenorhabditis elegans* | `N2_adult_male_Cook2019` | `microscopic_synaptic` | `WormAtlas_AP_DV_LR` (`um`) | Adapter ready; external files uncached |
| `celegans_witvliet2021_dev` | *Caenorhabditis elegans* | `NemaNode_developmental_series` | `microscopic_synaptic` | `NemaNode_3D` (`um`) | Adapter ready; external files uncached |
| `zebrafish_zbrain_6dpf` | *Danio rerio* | `ZBrain_6dpf_larval` | `mesoscopic_anatomical` | `ZBrain_6dpf_ref` (`um`) | Adapter ready; external files uncached |
| `mouse_microns_minnie65` | *Mus musculus* | `MICrONS_minnie65_visual_cortex` | `microscopic_synaptic` | `MICrONS_nm_4_4_40` (`nm`) | Bounded adapter ready; uncached |
| `mouse_allen_cell_types` | *Mus musculus* | `Allen_Mouse_Cell_Types` | `electrophysiology` | `Allen_CCF_v3` (`um`) | Adapter ready; uncached |
| `human_h01_temporal_cortex` | *Homo sapiens* | `H01_temporal_cortex_1mm3` | `microscopic_synaptic` | `H01_4_4_33nm` (`nm`) | Bounded adapter ready; uncached |
