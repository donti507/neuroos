# Complete Dataset Acquisition Manifest (Phase 5L Section 2)

**Module:** [`acquisition.py`](file:///e:/NeuroOS/src/neuroos/multispecies/acquisition.py) (`DATASET_ACQUISITION_MANIFEST`)  
**API:** `GET /api/v1/multispecies/manifest`

All 11 registered datasets across *Drosophila melanogaster*, *Caenorhabditis elegans*, *Danio rerio*, *Mus musculus*, and *Homo sapiens* carry explicit version, modality, coordinate space/units, source URL, license, commercial-use notes, and citation metadata. Resumable HTTP `Range` downloads (`resumable_download_with_checksum`) and offline *C. elegans* staging (`import_celegans_offline_bundle`) are verified in [`test_phase5l_integration.py`](file:///e:/NeuroOS/tests/test_phase5l_integration.py).
