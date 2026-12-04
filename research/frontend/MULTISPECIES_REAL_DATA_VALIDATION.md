# Multi-Species Real Data Validation Report (Phase 5L Section 2)

- **Drosophila (`fafb`, `mcns`, `hemibrain`, `banc`):** `IMPLEMENTED_AND_VERIFIED` over genuine local CX subnetworks + 139,255-neuron FAFB v783 index (`wb_index.db`).
- ***C. elegans* (`celegans_cook2019_*`, `celegans_witvliet2021_dev`):** Offline importer (`import_celegans_offline_bundle`) and resumable `Range` downloader verified; live OpenWorm GitHub download (`task-2326`) timed out under the host proxy environment → `BLOCKED_BY_EXTERNAL_DEPENDENCY` for automated online fetch.
- **Zebrafish, Mouse, Human:** Modality, bounded extraction (`max_nodes=5000`), and anti-whole-brain guards verified; external raw volumes remain `BLOCKED_BY_EXTERNAL_DEPENDENCY` (not cached locally).
