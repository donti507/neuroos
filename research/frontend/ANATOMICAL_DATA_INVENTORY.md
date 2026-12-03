# Anatomical Data Inventory & Coverage Matrix (Phase 5A)

**Date:** 2026-12-03  
**Integrity Rule:** Never fabricate missing anatomy, never assign one animal's morphology to another, and clearly distinguish **archived local assets** from **external public datasets**.

---

## 1. Cross-Dataset Coverage Matrix

| Dataset | Specimen / Sex | Native Coordinate Space | Connectivity Graph (Local Archive) | Neuron Skeletons / Meshes | Pre/Post Synapse Coords | Raw EM / Microscopy | Template Registration (`JRC2018F`) | Executable Rate Model (`NeuroTwin`) |
|---|---|---|---|---|---|---|---|---|
| **FlyWire (`fafb` v783)** | Adult female *D. melanogaster* | `FAFB14` (nm -> µm) | **Archived** (`433` compass neurons, `16,741` edges; `fafb_unfiltered`, `fafb_buhmann` also archived) | **Archived** (`433/433` skeletons in `flywire-783.ctsk`, `511,265` segments, CC-BY-4.0); whole-brain meshes external (Codex/CAVE) | **External** (CAVE / Codex API) | **External** (BossDB / Neuroglancer precomputed) | **External** (`navis-flybrains` `FAFB14 -> JRC2018F`) | **Validated** (46-case parity `<= 0.05°`) |
| **Male CNS (`mcns`)** | Adult male *D. melanogaster* | `MaleCNS` native (nm) | **Archived** (`434` compass neurons, `27,246` edges; `mcns_neuprint`, `mcns_v09` also archived) | **Missing locally** (`0` skeletons in `CTSK`; external via neuPrint/Janelia) | **External** (neuPrint API) | **External** (Janelia Neuroglancer) | **External** (male template; non-identical to female `JRC2018F`) | **Validated** (own + transplant parity) |
| **Hemibrain (`hemibrain` v1.2.1)** | Adult female partial central brain | `JRCFIB2018F` (8 nm voxels) | **Archived** (`409` compass neurons, `28,942` edges) | **Missing locally** (external via neuPrint `hemibrain:v1.2.1`) | **External** (neuPrint `synapses` table) | **External** (Janelia FIB-SEM precomputed) | **External** (`navis-flybrains` `JRCFIB2018F -> JRC2018F`) | **Validated** (own + transplant parity) |
| **BANC (`banc` v888 / `v626`)** | Adult female whole CNS (Brain + VNC) | `BANC` native (nm) | **Archived** (`419` compass neurons, `15,440` edges; `banc_v626` archived) | **Missing locally** (external via FlyWire/CAVE BANC) | **External** (CAVE BANC) | **External** (Neuroglancer precomputed) | **External** (`BANC -> JRC2018F` bridge) | **Validated** (own + transplant parity) |
| **Virtual Fly Brain (`VFB`)** | Multi-source *Drosophila* atlas | `JRC2018F` / `JRC2018U` (µm) | **External** (cross-linked to FlyWire/hemibrain) | **External** (FBbt neuropil & neuron `.obj`/SWC meshes) | **N/A** (atlas/ontology) | **External** (registered light-microscopy GAL4/split-GAL4 stacks) | **Native Reference** (`JRC2018F` / `JRC2018U`) | **None** (anatomy/ontology hub, not a dynamical model) |

---

## 2. Explicit Missing-Data & Licensing Guardrails

1. **No Cross-Animal Morphology Substitution:** Selecting `mcns`, `hemibrain`, or `banc` in the 3D Anatomy Explorer **must display an explicit "3D morphology not archived locally — topology/circuit view active"** state rather than rendering FlyWire's `flywire-783.ctsk` skeletons under another animal's name.
2. **Whole-Brain Simulation Boundary:** NeuroOS's validated rate simulator covers the **Central Complex compass circuit** (`409–434` neurons). Whole-brain simulation is explicitly disabled until a validated whole-brain dynamical model is implemented and preregistered.
3. **Licenses:**
   - FlyWire 783 skeletons (`flywire-783.ctsk`): **CC BY 4.0** (Schlegel & Jefferis 2024, Zenodo `10.5281/zenodo.10877326`).
   - Three.js r170: **MIT License**; Fonts (`Geist`, `JetBrains Mono`): **SIL OFL 1.1**.
