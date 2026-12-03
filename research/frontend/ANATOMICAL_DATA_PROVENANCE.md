# Anatomical Data Provenance (`ANATOMICAL_DATA_PROVENANCE.md`)

- **FlyWire 783 Skeletons (`flywire-783.ctsk`, `flywire-783-overview.ctsk`):**
  - **Source:** `sk_lod1_783_healed_ds2.parquet`, Schlegel & Jefferis (2024), Zenodo `https://zenodo.org/records/10877326` (DOI: `10.5281/zenodo.10877326`; FlyWire Dorkenwald et al. *Nature* 2024).
  - **License:** **CC BY 4.0**.
  - **Coordinate System & Units:** Native `FAFB14` nanometers converted to micrometers (`/ 1000`); external `JRC2018F` bridge documented via `navis-flybrains`.
  - **Checksums (SHA-256):**
    - `flywire-783.ctsk` (`10,233,968 B`, `433` neurons, `511,698` vertices, `511,265` segments): `102b511ff449ff1ad2d13e8d35b0b71b68ad21e523095af2f392eed94004e36a`
    - `flywire-783-overview.ctsk` (`2,620,808 B`, `433` neurons, `131,040` vertices, `130,607` segments): `a16d2d42efe78caaedb3fc095fa9b5cedb9eb53c962cdca159847327438b125d`
    - Source subset (`compass-neurons.parquet`): `f373005d749d094d70f4f97747d6891e981f719f62a2a7af40d35762dab409d7`
- **Connectome Graphs (`hd_networks_all.zip`):** Runtime SHA-256 checksums (`graph.checksum`) served by `/api/v1/anatomy/provenance/{version}` alongside dataset-specific native coordinate spaces (`MaleCNS_native`, `JRCFIB2018F`, `BANC_native`).
