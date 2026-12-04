# *Caenorhabditis elegans* Integration Report (Phase 5I Track C)

**Epistemic Status:** `EXPLORATORY` (Adapter & Schema Verified; External Data Uncached)  
**Module:** [`adapters.py`](file:///e:/NeuroOS/src/neuroos/multispecies/adapters.py) (`CElegansAdapter`)  
**Notebook:** [`12_celegans_connectome_analysis.ipynb`](file:///e:/NeuroOS/notebooks/12_celegans_connectome_analysis.ipynb)

## 1. Authoritative Sources & Licenses Verified

- **OpenWorm ConnectomeToolbox (`cect`):** `https://github.com/openworm/ConnectomeToolbox` — **MIT License** (integrates Varshney et al. 2011 and Cook et al. 2019 hermaphrodite & male whole-animal connectomes).
- **Cook et al. (2019):** *Nature* 571, 63–71 (`celegans_cook2019_hermaphrodite`, `celegans_cook2019_male`).
- **Witvliet et al. (2021) Developmental Connectomes:** `https://github.com/dwitvliet/nature2021`, `https://zenodo.org/record/5637219`, BossDB `witvliet2020` — **CC BY 4.0** (`celegans_witvliet2021_dev`).

## 2. Implemented Capabilities & Guardrails

- **Chemical + Electrical Separation:** `CElegansAdapter` separates directed chemical synapses (`chemical_adjacency`) from symmetrized electrical gap junctions (`electrical_adjacency`), and preserves `sensory` / `interneuron` / `motor` cell classes plus sex (`hermaphrodite` vs. `male`) and developmental stage (`adult` vs. `L1_L2_L3_adult`).
- **No Fabricated Data:** Because external OpenWorm/Cook2019 files are not cached locally in `data/species/c_elegans/`, `load_species_dataset("celegans_cook2019_hermaphrodite")` raises an explicit `FileNotFoundError` citing the authoritative repository and license.
- **Fixture Validation:** End-to-end ingestion of chemical + gap-junction *C. elegans* tables (`ASEL`, `AIYL`, `AIYR`, `SMDDL`), Parquet/Arrow/SQLite export, and gap-junction voltage propagation passed in [`test_phase5i_multispecies.py`](file:///e:/NeuroOS/tests/test_phase5i_multispecies.py).
