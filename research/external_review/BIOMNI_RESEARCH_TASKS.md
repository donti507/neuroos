# Stanford Biomni Biological Research Tasks

Biological questions identified during the NeuroOS audit that cannot be resolved from the current connectome archives alone and require literature/database investigation via **Stanford Biomni**.

---

## Module 1: NeuroTwin (Modelling & Calibration)
- **Question:** What biological mechanisms (e.g., short-term synaptic depression/facilitation, homeostatic intrinsic plasticity, dendritic saturation, or inhibitory feedback from non-CX circuits) prevent the runaway amplitude blow-up ($\times 34$ median under $+1\%$ uniform weight scaling) seen in unconstrained ReLU rate models?
- **Biomni Prompt:**
  > Search Drosophila central complex electrophysiology and calcium-imaging literature (Seelig & Jayaraman 2015, Kim et al. 2017, Turner-Evans et al. 2017, Noorman et al. 2024, Basnak et al. 2025) for empirical firing-rate bounds, conductance saturation, and homeostatic gain-control mechanisms in EPG, PEN_a, PEN_b, PEG, and Delta7 neurons. Identify biologically plausible nonlinearities or short-term plasticity rules that stabilize bump amplitude against $\pm 1$–$5\%$ synaptic gain perturbations.

## Module 2: NeuroTrust (Uncertainty Quantification & Robustness)
- **Question:** What is the biological inter-individual variability of Drosophila central-complex synapse counts across wild-type animals versus technical EM reconstruction noise (Scheffer 2025, Okuno et al. 2025), and do neurotransmitter receptor-density variations compensate for EM synapse-count differences?
- **Biomni Prompt:**
  > Retrieve quantitative comparisons of Drosophila central-complex connectivity across male CNS, hemibrain, FlyWire FAFB, and BANC (including Scheffer 2025 synapse-detection efficiency, Schlegel et al. 2024 cell-type reidentification, and Okuno et al. 2025). Evaluate evidence for biological compensation between synapse count and receptor/channel expression in EPG–Delta7–PEN motifs.

## Module 3: NeuroCausal (Causal Mechanism Investigation)
- **Question:** Which specific `ER1–6` ring-neuron subtypes and `PEN_a`/`PEN_b` sub-populations carry distinct visual, mechanosensory, and angular-velocity signals, and what are the experimentally observed effects of silencing `Delta7` vs. `PEG` vs. `PEN_a` in behaving flies?
- **Biomni Prompt:**
  > Summarize optogenetic and genetic silencing experiments (Kir2.1, GtACR1, TNT) targeting Delta7, PEG, PEN_a, PEN_b, and ER1–6 neurons in Drosophila head-direction circuits. Compare experimentally measured bump-persistence and drift phenotypes against in-silico ablation predictions (where Delta7 silencing disrupts ring stability).

## Module 4: NeuroProof (Function-Aware Proofreading)
- **Question:** In EM connectomics, do low-synapse-count connections ($3$–$4$ synapses) in the ellipsoid body and protocerebral bridge represent genuine functional synapses or predominantly false-positive/fragmented detections?
- **Biomni Prompt:**
  > Investigate EM-to-physiology calibration studies in Drosophila (e.g., paired EM and patch-clamp/calcium-imaging in the central complex and mushroom body) to determine the functional reliability of 1–4 synapse connections versus $\ge 5$ synapse connections, and whether specific neuropils (EB vs. PB) exhibit different false-positive rates across Princeton vs. Buhmann detectors.

## Module 5: NeuroExperiment (Experimental Design)
- **Question:** Which behavioral or sensory perturbation experiments best discriminate between a *slowly drifting continuous attractor* and a *discrete/broken attractor losing bump amplitude* in live Drosophila E-PG imaging?
- **Biomni Prompt:**
  > Review Drosophila head-direction perturbation protocols in DANDI 000289 (Basnak et al. 2025) and Noorman et al. (2024) (darkness bouts, low-contrast cues, open-loop visual jumps, and optogenetic turns). Identify observable signatures in E-PG population-vector amplitude and phase MSD that cleanly separate continuous-attractor drift from bump collapse.

## Module 6: NeuroReproduce (Reproducibility & Cross-Dataset Standards)
- **Question:** What standardized cell-type ontologies (FlyBase FBbt, Virtual Fly Brain, Schlegel et al. 2024) and NWB/DANDI metadata schemas are required to map ER subtypes unambiguously across male CNS (32 types), BANC (30), hemibrain (29), and FlyWire (19)?
- **Biomni Prompt:**
  > Map the exact ER1–ER6 subtype nomenclature differences across FlyWire FAFB v783, Janelia hemibrain v1.2.1, male CNS v1.0, and BANC v888 using Schlegel et al. (2024) and FlyBase/VFB ontologies, and specify the canonical NWB/DANDI metadata fields needed for reproducible cross-connectome benchmarking.
