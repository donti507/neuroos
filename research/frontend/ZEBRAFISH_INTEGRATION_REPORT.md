# Zebrafish (*Danio rerio*) Integration Report (Phase 5I Track D)

**Epistemic Status:** `EXPLORATORY` (Registry & Modality Guard Verified; External Volumes Uncached)  
**Module:** [`adapters.py`](file:///e:/NeuroOS/src/neuroos/multispecies/adapters.py) (`ZebrafishAdapter`)

## 1. Authoritative Resources & Licensing

- **Zebrafish Brain Browser (ZBB 2.0):** `https://github.com/BurgessLab/ZebrafishBrainBrowser`, Zenodo DOI `10.5281/zenodo.2560759` (~5.9 GB `zbb2.zip`), **CC BY 4.0** (Tabor et al., *eLife* 2019).
- **Z-Brain Atlas (6 dpf larval):** Randlett et al., *Nature Methods* 2015, open academic resource (`zebrafish_zbrain_6dpf`, `ZBrain_6dpf_ref`, units `um`).

## 2. Modality Separation & Limitations

- `zebrafish_zbrain_6dpf` is strictly typed as `ModalityType.MESOSCOPIC_ANATOMICAL` (transgenic expression & region masks), **not** single-synapse EM connectivity.
- `compare_connectomes` and `run_multispecies_simulation` explicitly raise `ValueError` if a researcher attempts to compare `zebrafish_zbrain_6dpf` directly against `MICROSCOPIC_SYNAPTIC` EM graphs or run synaptic spiking simulations on mesoscopic atlas regions.
- Loading uncached `zebrafish_zbrain_6dpf` raises `FileNotFoundError` with exact Zenodo/GitHub provenance.
