# NEUROOS_BIOLOGICAL_EVIDENCE.md

## Independent Biological Evidence Audit for NeuroOS

**Investigator role**: Independent computational and experimental neuroscience review.
**Platform audited**: NeuroOS, built on the ChessFly study (arXiv:2610.29205) [1], which compared nine versions of the Drosophila head-direction (compass) circuit — four flies (male CNS, hemibrain, FlyWire, BANC) and five same-fly variants — and showed that reconstruction differences rival biological individuality and break trained circuit models.
**Scope**: The six investigation tasks agreed with the author: (1) mechanisms stabilizing activity-bump amplitude, (2) reconstruction uncertainty versus biological variability, (3) experimental evidence for cell-type-specific interventions, (4) functional reliability of low-synapse-count connections, (5) experimental protocols distinguishing neural drift from bump collapse, (6) cross-connectome neuron nomenclature and biological data standards.
**Evidence grading used throughout**: **[ESTABLISHED]** = demonstrated in vivo/in vitro or in the connectome data itself; **[HYPOTHESIS]** = biologically plausible, supported by model-level or indirect evidence, not directly tested; **[PREDICTION]** = computational result awaiting experimental test.

---

## Executive summary

1. ChessFly's central quantitative result — that a change of synapse detector within one fly moves the circuit more than halfway to the smallest between-fly difference, while trained ring-attractor models fail on same-fly wiring variants — is internally consistent and aligned with independent measurements of synapse-detection variability across Drosophila EM pipelines (typically >40% differences in human-visible synapse counts between imaging modalities) [1, 2]. **[ESTABLISHED]**
2. The biological mechanisms ChessFly implicitly relies on (a persistent, robustly stabilized activity bump) are experimentally established at the level of bump persistence and updating, but the specific mechanism of **bump-amplitude stabilization** remains unresolved: cue informativeness modulates bump height and width, a second "network gain" dimension of population activity predicts drift dynamics, and several candidate mechanisms (inhibition-stabilized regimes, homeostatic synaptic plasticity, neuromodulatory gain rescaling) are supported by theory or by other circuits, not yet by direct compass experiments [3–9]. **[ESTABLISHED for persistence; HYPOTHESIS for amplitude stabilization]**
3. Cell-type-specific interventions in the compass are experimentally feasible and established (silencing EPG neurons disrupts sun menotaxis, landmark tracking, and odor-tracking heading stability), which directly supports NeuroOS's cell-type-gain parameterization as biologically addressable [10–14]. However, ChessFly's cell-type-gain refit (30 parameters) is a **computational prediction**, not an established biological mechanism.
4. Low-synapse-count connections are the least reliable part of connectome data (false negatives dominate; thresholds change circuit identity), and recent functional work shows weak connections contribute little to functional predictions — consistent with ChessFly's finding that threshold changes alone move the circuit substantially [1, 15–17]. **[ESTABLISHED]**
5. Fly compasses drift smoothly in darkness rather than collapse; ChessFly quantified long-timescale drift (mean squared bump–heading offset of 40.4 rad² in darkness versus 5.2 rad² with a bright cue at a 40 s lag) but could not establish a short-timescale excess drift (difference 0.024 rad²/s, 95% CI including 0) [1, 18]. A distinguishing protocol is proposed in Task 5. **[ESTABLISHED for gradual degradation; protocol is a PREDICTION-level proposal]**
6. Cross-connectome nomenclature now has an operational foundation (consensus cell-type atlas, type-assignment from connectivity, ontology standards), which NeuroOS should adopt rather than reinvent [19–22].

**Bottom line for NeuroOS**: the biological assumptions embedded in ChessFly-style models are mostly *not* wrong, but they are *incomplete*: the literature supports bump persistence and drift, supports reconstruction uncertainty as a first-order problem, and provides the genetic tooling for cell-type interventions — but the amplitude-stabilization mechanism, the functional weight of weak connections in this circuit, and the transfer of cell-type gains across reconstructions remain open and should be treated as testable model features, not facts.

---

## Task 1 — Biological mechanisms that stabilize neural activity bump amplitude

### What is experimentally established

- **Bump persistence and updating.** The EPG population in the ellipsoid body maintains a single activity bump that persists in darkness and tracks the fly's turning movements — the foundational physiological result [4]. The bump is overwritten by optogenetic input and then maintained by the circuit with naturalistic dynamics, establishing ring-attractor dynamics physiologically rather than only by model fit [3]. **[ESTABLISHED]**
- **Updating by angular velocity.** P-EN neurons shift the bump in proportion to angular velocity; reciprocal P-EN/EPG connectivity implements angular integration, and the bump remains anchored during turns in darkness [23–25]. **[ESTABLISHED]**
- **Ultrastructural substrate.** Electron-microscopy reconstruction of the compass circuit identified the motifs hypothesized to maintain the representation in darkness (recurrent EPG excitation plus Δ7-mediated global inhibition), update it on turning, and tether it to visual cues, with RNA profiling of the identified cell types [26, 27]. **[ESTABLISHED — anatomy; proposed roles of the motifs rest on functional modeling]**
- **Amplitude is modulated by cue reliability.** Increasing cue informativeness improves encoding accuracy and produces a **narrower and higher** bump; conflicting-cue weighting is explained by an attractor model with plastic sensory synapses [5]. This is the clearest direct evidence that bump amplitude is an actively regulated circuit variable, not a fixed model constant. **[ESTABLISHED]**
- **A second population dimension — network gain.** In the thalamic head-direction system, population activity varies along a second dimension (network gain) especially during cue conflict and ambiguity; gain predicts realignment and drift speed and maintains a memory trace of the previously displayed landmark in darkness [6]. By homology, this reframes "bump amplitude" as a regulated population variable rather than an incidental byproduct. **[ESTABLISHED in rodent thalamus; HYPOTHESIS in fly]**

### Candidate amplitude-stabilization mechanisms, with grading

| Mechanism | Evidence | Grade |
|---|---|---|
| Recurrent EPG self-excitation maintaining the bump | Connectome + spiking model arguments that EPG self-recurrence ensures bump persistence [28] | **[HYPOTHESIS]** (anatomy established [26]; functional role modeled, not directly silenced) |
| Δ7 global inhibition stabilizing amplitude | Connectome-based models where Δ7-mediated inhibition contains the bump [28, 29]; hybrid ring/Δ7 inhibition models perform best [29] | **[HYPOTHESIS]** |
| Inhibition-stabilized / stabilized-supralinear regime (feedback inhibition dynamically stabilizes supralinear excitation) | Established theory in cortex [7, 30]; no direct test in the fly compass | **[HYPOTHESIS for this circuit]** |
| Homeostatic synaptic plasticity preserving coding reliability | Demonstrated in the Drosophila olfactory system: reduced release probability disrupts coding, compensated by active-zone/homeostatic adjustment [8] | **[HYPOTHESIS for the compass]** |
| Neuromodulatory gain rescaling (cell-type-specific gains compensating connectome heterogeneity) | Biswas et al. showed all four compass connectomes map onto a ring attractor after rescaling a handful of cell types, interpretable as neuromodulation [9] | **[PREDICTION]** |
| Hidden symmetries in heterogeneous connectivity supporting ring dynamics | Noorman et al. and follow-up work [31] | **[PREDICTION]** |
| Octopamine-driven plasticity of heading tuning | Two-photon imaging preprint: visual-cue anchoring of EPG tuning is instructed by octopamine [32] | **[HYPOTHESIS]** (preprint, not yet peer-reviewed) |
| Disinhibition gating persistent attractor states | In the fly navigation center, hΔK–PFG recurrent excitation with fast inhibition gates a persistent goal signal on/off [33] | **[ESTABLISHED for a *different* attractor in the same brain region]** — mechanistically relevant precedent for how NeuroOS could gate bump amplitude |

### Limitations

- No experiment has yet directly manipulated and rescued bump **amplitude** in the compass (e.g., partial Δ7 silencing with amplitude readout). All amplitude-stabilization mechanisms remain model-level or borrowed from other circuits.
- Calcium imaging (GCaMP) complicates amplitude claims: indicator saturation and nonlinearity confound absolute amplitude measures; only relative amplitude comparisons within a study are safe.
- ChessFly's own models achieved a slowest-mode multiplier of 0.998–1.014 — a knife-edge solution where any weight change makes the bump drift or vanish [1]; this fragility is a property of the training scheme, and there is no experimental evidence that the fly solves the problem the same way.

### NeuroOS relevance and recommended improvements

1. **Represent amplitude/gain as an explicit state variable** alongside bump phase, mirroring the network-gain dimension of [6]; predict that gain should co-vary with cue informativeness as in [5].
2. **Implement a homeostatic gain-control term** (per-cell-type, slow-timescale) rather than fixing gains; this is biologically motivated by [8] and computationally motivated by the cell-type rescaling of [9].
3. **Test amplitude-stability claims in silico** against the published drift data (DANDI 000289 [18]) before claiming a stabilization mechanism.

**Datasets for independent testing**: DANDI 000289 (two-photon EPG imaging with cues of varying reliability) [18]; the compass connectomes (Task 2).

---

## Task 2 — Reconstruction uncertainty versus biological variability

### What is established

- **ChessFly's core result.** Across nine versions of the compass circuit, a change of synapse detector within one fly changed the circuit more than halfway to the smallest between-fly difference on four distance measures; proofreading differences were smaller but metric-dependent; left–right halves of one fly differed no more than random halves; between-fly wiring distances were 0.11–0.21 on the study's scale while a same-fly filtering variant (0.022) already broke trained models [1]. **[ESTABLISHED as a controlled same-fly comparison]**
- **Imaging modality effects are large and independently documented.** Isotropic FIB-SEM reconstructions show more human-visible synapses than microtome-sectioned reconstructions, typically by **more than 40%**, across FANC, MANC, FAFB (original and new synapses), male CNS, BANC, and hemibrain — establishing that a major share of inter-dataset synapse-count differences is technical, not biological [2]. Newer deep-learning synapse detectors also systematically change counts in challenging regions [34]. **[ESTABLISHED]**
- **Cell-type identity itself carries reconstruction uncertainty.** Of 8,453 annotated FlyWire cell types, 3,643 had been proposed in the hemibrain, but **about one-third of hemibrain cell types could not be reliably reidentified** in FlyWire; the study therefore redefined "cell type" as cells more similar to cells in another brain than to any cell in the same brain, and provided heuristics for cross-brain connection reliability [19]. **[ESTABLISHED]**
- **Inter-animal wiring variability is real but bounded.** The FlyWire analysis found broad stereotypy with occasional variability in neuron count and connectivity, and evidence for functional homeostasis (mushroom body absolute excitatory input adjusted while the excitation/inhibition ratio is maintained) [19]. In C. elegans, whole-animal connectomes of both sexes [35] and brain-wide contactome analysis show that neuronal contact predicts connectivity and quantify stereotypy versus variability [36]; developmental analyses show large structural plasticity despite an invariant neuron count [37]. **[ESTABLISHED]**
- **Data-release discipline matters.** FlyWire explicitly notes false-negative synapses dominate, advises analysis-specific thresholds, and publishes thresholded connection tables (Codex) [15]; the hemibrain is versioned in DVID so any release is reproducible [38]; neuPrint provides open programmatic access with versioned datasets [22]. ChessFly's own pipelines (MaleCNS v1.0, FlyWire FAFB v783, BANC v888 from FlyWire Codex; hemibrain v1.2.1 from neuPrint) exemplify the reporting standard [1]. **[ESTABLISHED as community practice]**

### Key quantitative comparison

| Source of difference | Magnitude | Source |
|---|---|---|
| Same-fly synapse-detector change | >½ of the smallest between-fly distance (4 metrics) | [1] |
| Same-fly proofreading-release change | up to between-fly scale, metric-dependent | [1] |
| FIB-SEM vs microtome synapse visibility | typically >40% | [2] |
| Hemibrain cell types not reliably reidentified in FlyWire | ~1/3 of proposed types | [19] |
| Between-fly compass wiring distance | 0.11–0.21 (study scale) | [1] |

### Limitations

- ChessFly's design integrates biology and pipeline: only one fly pair shares a pipeline, so between-fly distances are an upper bound on individuality (the authors state this) [1].
- Between-fly distances at single-neuron level are upper bounds because neurons are matched by inferred wiring maps, which add residual error [1].
- Measurement effects were estimated in only two flies (synapse detector in FlyWire; proofreading in BANC) [1].
- Independent replication of the same-fly multi-detector comparison has not yet been published by another group.

### NeuroOS relevance and recommended improvements

1. **Provenance is mandatory**: every NeuroOS model should record dataset, release/version, synapse table (detector), connection threshold, and proofreading state — exactly the five fields ChessFly recommends [1].
2. **Treat weights as distributions**: parameterize connectome weights with uncertainty (e.g., detector-level variance from [2, 34]) instead of point estimates; propagate through the model.
3. **Robustness gates**: before interpreting any trained NeuroOS model, apply ChessFly's two trivial checks — 1% global weight scaling and transfer to a second reconstruction of the same circuit [1].

**Datasets**: FlyWire FAFB v783 [15, 39], hemibrain v1.2.1 [38, 40], male CNS v1.0 [41], BANC v888 [42], MANC [43].

---

## Task 3 — Experimental evidence for cell-type-specific interventions

### What is established

- **Genetic access is solved for this circuit.** Split-GAL4 driver lines exist for individual or small subsets of about half of central-complex cell types, with neuropeptide/receptor characterization [44], and a resource of 3,060 adult-CNS split-GAL4 lines linked to connectomes through NeuronBridge image search [14, 45, 46]. Earlier GAL4 collections provide the enhancer base [47, 48]. **[ESTABLISHED]**
- **EPG silencing phenotypes are established and behavior-specific.**
  - Silencing EPG compass neurons abolishes sun menotaxis: flies with silenced EPG position the sun in front instead of holding arbitrary headings; responses to a stripe are spared [10, 11]. **[ESTABLISHED]**
  - Kir2.1-mediated EPG silencing removes the fly's visual compass in naturalistic environments [13]. **[ESTABLISHED]**
  - GtACR1 silencing of EPG disrupts heading maintenance during odor tracking in flying flies, with appropriate controls [12]. **[ESTABLISHED]**
- **Bump overwriting (causal control of the representation).** Optogenetic stimulation overwrote the EPG population representation with an artificial one, maintained thereafter by the circuit — the strongest existing demonstration that the EPG bump is causally load-bearing and that the circuit accepts exogenous cell-type-specific input [3]. **[ESTABLISHED]**
- **Cell-type-specific effects can contradict naive expectations.** Behavioral effects of perturbing central-complex/polarized-light pathways are protocol-dependent and sometimes contradictory across studies [49], and a visuomotor-competition study shows the compass update signal is constructed from motor estimates with context-dependent optic-flow incorporation [50]. **[ESTABLISHED — caution against single-protocol conclusions]**

### What is hypothesis or prediction

- ChessFly's **refit of ~30 cell-type gains** repaired filtering-level but not detector-level or fly-to-fly differences [1]. This is a **[PREDICTION]**: it predicts that per-cell-type gain parameters (e.g., via Neuromodulation or cell-type-specific manipulations) are the biological variables that absorb connectome differences. No experiment has tested it.
- The corresponding biological hypothesis — neuromodulatory or homeostatic cell-type-specific rescaling, computationally instantiated by Biswas et al. [9] — remains **[HYPOTHESIS]**.
- Neurotransmitter identity is inferred rather than measured for many types [15]; silencing phenotypes therefore may include developmental or off-target contributions.

### Limitations

- Published interventions are mostly *silencing* (loss of function) or *overwriting*; they do not implement the smooth **gain modulation** that NeuroOS's cell-type-gain parameterization assumes. Tools for graded gain changes exist in principle (e.g., temperature-gated dynamin/shibire, graded optogenetic illumination [12, 51]) but have not been used to test gain refit predictions.
- Silencing a cell type for minutes can engage compensation (homeostatic plasticity, [8]); acute-optogenetic and chronic-conditional results may differ.

### NeuroOS relevance and recommended improvements

1. **Design the discriminating experiment**: take a NeuroOS model trained on one connectome, refit only the ~30 cell-type gains, and predict behavior/bump dynamics under **graded** optogenetic gain changes of specific cell types (e.g., EPG, P-EN, Δ7) — then test with existing split-GAL4 lines [14]. If gain-refit predictions hold behaviorally, the cell-type-gain hypothesis is validated; if not, per-neuron parameters are required.
2. **Use the sun-menotaxis assay** [10, 11] as the standard behavioral readout for compass-model interventions because it is cell-type-specific, quantitative, and replicated.
3. **Flag neurotransmitter identity as inferred** in NeuroOS metadata; sensitivity-test models under identity reassignment [15].

---

## Task 4 — Functional reliability of low-synapse-count connections

### What is established

- **Low-count connections are where measurement error lives.** False-negative synapses dominate connectome error, and FlyWire recommends analysis-specific thresholding; published thresholded tables exist [15]. Insect-brain analyses use left–right compensating thresholds (a connection accepted if ≥1% of input on either side with opposite-side compensation) [52]. ChessFly removed pairs with fewer than 3 synapses and showed that threshold changes move the circuit on a scale that breaks models [1]. **[ESTABLISHED]**
- **Weak connections weakly predict function.** In a functional connectomics study pairing connectomes with cell-type-specific two-photon receptive-field recordings in the fly visual system, functional similarity between connected pairs was only meaningfully constrained by **strong** connections; strong connections are infrequent, and connectomic predictions of neuronal function are constrained by them rather than by the weak majority [16]. **[ESTABLISHED for the visual system]**
- **Weak links are largely dispensable at the output level (model study).** Function-preserving sparsification of the Drosophila connectome retains 79% of feeding output with 6% of edges when weak synapses are pruned — i.e., the weak-edge mass is often functionally compressible, but which weak edges matter depends on connection strength, wiring placement, network state, and task [17]. **[PREDICTION-level model result]**
- **Synaptic transmission is inherently stochastic.** Central synapses show release failures and quantal fluctuation; cortical excitatory synapses are far less reliable than the spikes they drive, making synapses the bottleneck for faithful transmission [53]. Release probability is actively regulated at single-synapse level [54], and low release probability can *improve* signal reconstruction from vesicle-release events [55]. Homeostatic synaptic plasticity rescues neural coding reliability when release probability drops, demonstrated in the Drosophila olfactory system [8]. **[ESTABLISHED]**

### Interpretation for the compass

- A "low-synapse-count connection" in a connectome is the convolution of three things: (i) a genuinely weak biological connection, (ii) stochastic under-detection (false negatives dominate [2, 15]), and (iii) release probability at the biological synapses themselves [53]. These cannot be separated from connectome data alone. **[HYPOTHESIS — decomposition]**
- ChessFly's result that same-detector changes move the circuit halfway to between-fly distance implies that much of the "weak-connection" structure in any single reconstruction is detector-dependent — so NeuroOS should not hard-delete them but model them stochastically. **[PREDICTION]**

### Limitations

- No direct experimental measurement of the functional contribution of identified weak (<3 synapse) connections in the compass exists; [16] covers the visual system, and compass neurons' functional connections have not been mapped to receptive fields at that standard.
- The compression result [17] is task- and state-dependent and should not be generalized to all outputs.

### NeuroOS relevance and recommended improvements

1. **Stochastic weak connections**: implement connections below the detection threshold as probabilistic (Bernoulli-per-trial with release-probability-style parameters [54, 55]) rather than deterministic 0/1, and test whether this reproduces the drift robustness that deterministic models lack [1].
2. **Strong-connection-first validation**: validate model predictions against strong connections only, where functional predictiveness is established [16], then test whether adding weak connections improves or degrades predictions.
3. **Threshold sensitivity reports**: every NeuroOS result table should include the threshold used and a repeat at threshold±1 synapse [1, 15].

---

## Task 5 — Experimental protocols that distinguish neural drift from bump collapse

### What is established

- **The fly bump degrades gradually, not catastrophically.** ChessFly's analysis of DANDI 000289 (15 flies, E-PG imaging in the protocerebral bridge; bright cue, low-contrast cue, darkness) found the variance of the bump–heading offset increased freely and faster without a cue: mean squared offset of **40.4 rad² in darkness** (95% CI 25.6–57.7) vs **18.1 rad²** with a low-contrast cue vs **5.2 rad²** with a bright cue at a 40 s lag — roughly an order of magnitude difference [1, 18]. **[ESTABLISHED]**
- **Short-timescale drift could not be established.** A diffusion fit (MSD = 2Dt + 2σ²) on no-turning runs gave D = 0.047 rad²/s in darkness (CI 0.013–0.103) vs 0.023 rad²/s with a bright cue (CI 0.011–0.035); the difference (0.024 rad²/s) includes zero. The method itself was validated on simulated bumps (estimates within −5.2% to +2.2% of true D) [1]. **[ESTABLISHED method; negative result for short-timescale excess drift]**
- **Persistence under cue removal is the norm across species.** The fly bump settles into a single bump in darkness and tracks turning [4]; it is maintained when the visual stimulus is removed [25, 56]. Rodent head-direction cells maintain firing in darkness over minutes [57], persistent firing survives cue removal in postsubiculum in vitro [58], and multimodal cue anchoring supports stable coding in sighted and blind animals [59]. **[ESTABLISHED]**
- **Drift dynamics have structure.** In the thalamic HD system, drift is predicted by the network-gain dimension, and the representation returns to baseline after brief but not longer exposures to a rotated cue — drift is a regulated, history-dependent process, not free diffusion [6]. Cue informativeness modulates bump height/width [5], and octopamine-dependent plasticity reshapes tuning anchoring [32]. **[ESTABLISHED]**

### A protocol that distinguishes drift from collapse (proposed, testable)

The failure mode differs mechanistically: **drift** = the bump persists with roughly preserved amplitude/width while its phase decorrelates from true heading (or from any anchor); **collapse** = amplitude/width fall below detection or the population loses its 1-D ring manifold (winding-number loss). No published protocol enforces simultaneous measurement of both, which is the discriminating feature. Concretely:

1. **Simultaneous dual readout**: track bump phase (population-vector angle) **and** bump amplitude/width per frame; predefine collapse as (amplitude below x% of cue-present baseline for >1 s) or winding-number loss in the top-2-PC plane, following ChessFly's preregistered ring criteria (top-2 PCs ≥70% variance; dominant persistent-homology feature; Jacobian return multiplier criterion) [1]. **[PREDICTION — proposed standard]**
2. **Cue-reappearance reacquisition test**: after N seconds of darkness, re-present the cue and measure whether the bump (a) re-anchors at the stored offset (drift with preserved representation), (b) re-anchors at a shifted offset equal to accumulated self-motion (pure drift), or (c) requires full relearning/reanchoring from scratch (collapse). The experience-dependent recalibration literature [6] predicts (b)-like behavior for short dark epochs. **[PREDICTION]**
3. **Amplitude-independent phase tracking**: use the gain dimension [5, 6] as a covariate — if phase diffusion coefficients (D) rise when gain falls but amplitude stays above baseline, that is drift; if D is uninformative because amplitude is lost, that is collapse. **[PREDICTION]**
4. **Cross-validate against model behavior**: ChessFly could not compare fly drift with model drift because its trained networks are deterministic and possess no inherent drift [1] — any NeuroOS comparison must therefore add explicit noise/stochastic-synapse dynamics (Task 4) to generate model drift. **[ESTABLISHED limitation]**

### Limitations

- GCaMP kinetics buffer fast amplitude dynamics; collapse on sub-second timescales may be invisible.
- ChessFly's short-timescale dark-drift estimate has a CI including zero: the experiment cannot yet resolve whether darkness adds short-timescale drift at all [1].
- Population-vector phase assumes a stable 1-D manifold — precisely what collapse destroys; the persistent-homology check should be run per epoch, not averaged.

**Dataset for testing**: DANDI 000289 [18] (two-photon EPG imaging, cues of varying reliability, 15 flies).

---

## Task 6 — Cross-connectome neuron nomenclature and biological data standards

### What is established

- **A consensus cell-type atlas exists.** FlyWire's whole-brain annotation defines 8,453 cell types (3,643 shared with hemibrain proposals; 4,581 new), a quantitative cross-brain definition of cell type, heuristics for connection reliability across brains, and an open-source toolchain for comparative connectomics [19]. **[ESTABLISHED]**
- **Type assignment from connectivity is now automated.** NTAC assigns neuronal types from connectivity alone with near-70% accuracy on fly visual systems and 52% on the full brain (thousands of types), enabling cross-dataset mapping where anatomy is ambiguous [20]. **[ESTABLISHED as a tool with quantified accuracy]**
- **Infrastructure standards are mature.** neuPrint provides open, versioned, programmatic access to EM connectomics with cell-type queries [22]; FlyWire provides the community proofreading platform and stable materializations [39]; NeuronBridge links light-level morphology to connectome reconstructions for cross-modality matching [46]; the hemibrain's DVID versioning makes any release exactly reproducible [38].
- **Ontology-level standards.** The Neuron Phenotype Ontology provides a FAIR, automatable scheme for proposing and classifying neuron types interoperable with existing naming schemes [21]; the BRAIN Initiative cell-census ecosystem (BICCN/BICAN) defines layered standards for cross-species, cross-lab cell-type data including stable identifiers and standardized nomenclature [60–63]. **[ESTABLISHED as community standards]**
- **The naming problem is concrete in this circuit.** ChessFly mapped compass cell types across four datasets via wiring-based correspondences validated by anatomical labels, collapsing families (EPG, EPGt, PEN_a, PEN_b, PEG, Δ7, ER1/2/3a/3d) — and, per [19], about one-third of hemibrain types could not be reliably reidentified in FlyWire, so name identity does not guarantee type identity across datasets [1, 19]. **[ESTABLISHED]**

### Recommended standard for NeuroOS (proposal)

1. **Composite neuron identifier**: `{dataset, release/version, bodyID, consensus-type, type-confidence, neurotransmitter-status(measured|inferred)}`, following [19] for consensus types, [22] for dataset access, and [21] for evidence-coded naming.
2. **Cross-connectome mapping table**: one row per cross-dataset correspondence with the evidence used (wiring-based, anatomical, NTAC score [20]); ChessFly's wiring-based correspondence method [1] is the template.
3. **Provenance block per model** (from ChessFly's recommendations [1]): dataset, version, synapse table/detector, connection threshold, proofreading release.
4. **Never treat names as ground truth**: cell-type name identity across datasets is a hypothesis with quantifiable reliability [19]; NeuroOS analyses should propagate mapping confidence.

### Limitations

- The consensus atlas covers the *brain*; nerve-cord datasets (BANC, MANC) use parallel but not identical naming pipelines [42, 43].
- Cross-dataset automated typing accuracy drops sharply for the full brain (52% [20]); automated mappings need manual validation for compass-critical types.

---

## Consolidated recommendations for NeuroOS model improvements

| # | Improvement | Basis | Status |
|---|---|---|---|
| 1 | Noise-trained / robustness-regularized training instead of clean knife-edge training (accept lower precision for transfer) | ChessFly: noise training enabled partial transfer across connectomes [1]; model-selection stability issues documented [64] | **[PREDICTION, supported in one model class]** |
| 2 | Hidden-symmetry-constrained parameterization so heterogeneous connectomes support ring dynamics without knife-edge tuning | [9, 31] | **[PREDICTION]** |
| 3 | Explicit network-gain/amplitude state variable with homeostatic gain control | [5, 6, 8] | **[HYPOTHESIS]** |
| 4 | Stochastic (release-probability) weak connections instead of threshold deletion | [15, 53–55] | **[PREDICTION]** |
| 5 | Cell-type-gain refit as the transfer mechanism, tested behaviorally with graded optogenetic gain changes | [1, 9, 14] | **[PREDICTION — directly testable]** |
| 6 | Mandatory provenance + two robustness gates (1% weight scaling; same-fly variant transfer) before interpreting any trained model | [1, 2, 15] | **[ESTABLISHED as best practice]** |
| 7 | Drift-vs-collapse protocol with simultaneous amplitude/width readout and cue-reappearance reacquisition | Task 5; [1, 6, 18] | **[PROPOSED PROTOCOL]** |

## Independent public datasets for testing

| Dataset | Identifier / access | Use for NeuroOS |
|---|---|---|
| FlyWire whole-brain connectome (FAFB) | FlyWire Codex, FAFB v783; 139,255 neurons, ~5×10⁷ synapses [15, 39] | Primary wiring; threshold sensitivity |
| Hemibrain central brain | neuPrint, hemibrain v1.2.1 [22, 38, 40] | Cross-fly comparison; versioned ground truth |
| Male CNS connectome | male CNS v1.0 (Codex/neuPrint) [41] | Sex-dimorphic wiring comparison |
| BANC (brain + nerve cord) | BANC v888 (Codex); distributed-control analysis [42] | Brain–cord circuits; proofreading-release sensitivity |
| MANC (male VNC) | public release v1.2.1 / CAVE materialization v1178 [43, 65] | Motor-output pathways |
| EPG two-photon imaging, cues of varying reliability | DANDI 000289 [18] | Drift, gain, amplitude analyses |
| Split-GAL4 driver resource | 3,060 adult-CNS lines; NeuronBridge search [14, 45, 46] | Intervention design |
| C. elegans whole-animal connectomes (both sexes) | [35, 36] | Cross-species variability benchmarks |
| Cell-type effective-rank analyses of four connectomes | Zenodo doi:10.5281/zenodo.22760813 [66] | Connectome-structure benchmarks |

## Overall limitations of this audit

- ChessFly (arXiv:2610.29205) is a 2026 preprint with a Zenodo preregistration (doi:10.5281/zenodo.23382486); its exploratory analyses (noise sweep, cell-type refit, same-fly transfer) are explicitly unpreregistered and uncorrected for multiple comparisons [1]. Its conclusions should be treated as strong but not yet independently replicated.
- Some supporting works are themselves preprints ([2, 9, 17, 31, 32, 34, 67]); findings from them are graded accordingly.
- Quantitative comparisons across the fly and rodent head-direction literatures assume circuit homology at the level of attractor dynamics only; stronger homology claims are not supported here.

## References

1. Md Ali Ashraf Yad, Nazifa Tabassum Nabila. Reconstruction differences rival individual differences in the fly compass connectome and break trained circuit models. arXiv. 2026. doi:10.48550/arxiv.2610.29205.
2. Louis K. Scheffer. Synapse Detection Efficiency in EM Drosophila Connectomics. bioRxiv. 2025. doi:10.1101/2025.10.16.682869.
3. Sung Soo Kim, Hervé Rouault, Shaul Druckmann, et al. Ring attractor dynamics in the Drosophila central brain. Science. 2017. doi:10.1126/science.aal4835.
4. Johannes D. Seelig, Vivek Jayaraman. Neural dynamics for landmark orientation and angular path integration. Nature. 2015. doi:10.1038/nature14446.
5. Melanie Ailín Basnak, Anna Kutschireiter, Tatsuo S. Okubo, et al. Multimodal cue integration and learning in a neural representation of head direction. Nature Neuroscience. 2025. doi:10.1038/s41593-024-01823-z.
6. Zaki Ajabi, Alexandra T. Keinath, Xue-Xin Wei, et al. Population dynamics of head-direction neurons during drift and reorientation. Nature. 2023. doi:10.1038/s41586-023-05813-2.
7. Rubin D, Van Hooser S, Miller K. The stabilized supralinear network: A unifying circuit motif underlying multi-input integration in sensory cortex. Neuron. 2015. doi:10.1016/j.neuron.2014.12.026. PMCID: PMC4344127.
8. Eyal Rozenfeld, Nadine Ehmann, Julia E. Manoim, et al. Homeostatic synaptic plasticity rescues neural coding reliability. Nature Communications. 2023. doi:10.1038/s41467-023-38575-6.
9. Tirthabir Biswas, Angel Stanoev, Sandro Romani, et al. From the fly connectome to exact ring attractor dynamics. bioRxiv. 2024. doi:10.1101/2024.11.01.621596.
10. Ysabel Milton Giraldo, Katherine J. Leitch, Ivo G. Ros, et al. Sun Navigation Requires Compass Neurons in Drosophila. Current Biology. 2018. doi:10.1016/j.cub.2018.07.002.
11. Warren TL, Giraldo YM, Dickinson MH. Celestial navigation inDrosophila. Journal of Experimental Biology. 2019. doi:10.1242/jeb.186148.
12. Siliciano AF, Minni S, Morton C, Dowell CK, Eghbali NB, Busch SE, et al. A vector-based strategy for olfactory navigation in Drosophila. Nature. 2026. doi:10.1038/s41586-026-10827-7.
13. Haberkern H, Chitnis SS, Hubbard PM, Goulet T, Hermundstad AM, Jayaraman V. Maintaining a stable head direction representation in naturalistic visual environments. bioRxiv (Cold Spring Harbor Laboratory). 2022. doi:10.1101/2022.05.17.492284.
14. Geoffrey W Meissner, Allison Vannan, Jennifer Jeter, et al. A split-GAL4 driver line resource for Drosophila neuron types. eLife. 2025. doi:10.7554/elife.98405.3.
15. Sven Dorkenwald, Arie Matsliah, Amy Robinson Sterling, et al. Neuronal wiring diagram of an adult brain. Nature. 2024. doi:10.1038/s41586-024-07558-y.
16. Currier TA, Clandinin TR. Infrequent strong connections constrain connectomic predictions of neuronal function. Cell. 2025. doi:10.1016/j.cell.2025.05.007.
17. Donggyu An. How sparse can a fly-brain model be? Connection strength, wiring placement, network state and task jointly determine function-preserving compression of the Drosophila connectome. bioRxiv. 2026. doi:10.64898/2026.09.19.752860.
18. Melanie Ailín Basnak RIW. Two-photon calcium imaging of EPG cells in Drosophila Melanogaster presented with cues of varying reliability. DANDI Archive. 2024. doi:10.48324/dandi.000289/0.240801.1040.
19. Philipp Schlegel, Yijie Yin, Alexander Shakeel Bates, et al. Whole-brain annotation and multi-connectome cell typing of Drosophila. Nature. 2024. doi:10.1038/s41586-024-07686-5.
20. Schwartzman G, Jourdan B, García-Soriano D, Matsliah A. NTAC: Neuronal type assignment from connectivity. Nature Communications. 2026. doi:10.1038/s41467-025-68044-1.
21. Tom Gillespie, Shreejoy J. Tripathy, Mohameth François Sy, et al. The Neuron Phenotype Ontology: A FAIR Approach to Proposing and Classifying Neuronal Types. Neuroinformatics. 2022. doi:10.1007/s12021-022-09566-7.
22. Plaza SM, Clements J, Dolafi T, Umayam L, Neubarth NN, Scheffer LK, et al. neuPrint: An open access tool for EM connectomics. Frontiers in Neuroinformatics. 2022. doi:10.3389/fninf.2022.896292.
23. Daniel B. Turner-Evans, Stephanie Wegener, Hervé Rouault, et al. Angular velocity integration in a fly heading circuit. eLife. 2017. doi:10.7554/elife.23496.
24. Green J, Adachi A, Shah K, Hirokawa J, Magani P, Maimon G. A neuronal circuit architecture for angular integration in Drosophila. Nature. 2017. doi:10.1038/nature22343. PMCID: PMC6320684.
25. Ta-Shun Su, Wan-Ju Annabelle Lee, Yu-Chi Huang, et al. Coupled symmetric and asymmetric circuits underlying spatial orientation in fruit flies. Nature Communications. 2017. doi:10.1038/s41467-017-00191-6.
26. Daniel B. Turner-Evans, Kristopher Torp Jensen, Saba Rasheed Ali, et al. The neuroanatomical ultrastructure and function of a biological ring attractor. Neuron. 2021. doi:10.1016/j.neuron.2021.04.016.
27. Brad K. Hulse, Hannah Haberkern, Romain Franconville, et al. A connectome of the Drosophila central complex reveals network motifs suitable for flexible navigation and context-dependent action selection. eLife. 2021. doi:10.7554/elife.66039.
28. Stentiford R, Knight JC, Nowotny T, Philippides A, Graham P. Estimating orientation in natural scenes: A spiking neural network model of the insect central complex. PLOS Computational Biology. 2024. doi:10.1371/journal.pcbi.1011913.
29. Chang N, Huang HP, Lo CC. Global inhibition in head-direction neural circuits: a systematic comparison between connectome-based spiking neural circuit models. Journal of Comparative Physiology A. 2023. doi:10.1007/s00359-023-01615-z.
30. Ahmadian Y, Rubin DB, Miller KD. Analysis of the Stabilized Supralinear Network. Neural Computation. 2013. doi:10.1162/neco_a_00472.
31. Brad K. Hulse, P.B. Aneesh, Sandro Romani, et al. Hidden symmetries in network connectivity support ring attractor dynamics in the fly's neural compass. bioRxiv. 2026. doi:10.64898/2026.05.18.725766.
32. Plitt M, Turner-Evans D, Co J, Layden A, Eddison M, Ray R, et al. Octopamine instructs head direction plasticity. bioRxiv : the preprint server for biology. 2025. doi:10.64898/2025.12.11.693783. PMCID: PMC12724720.
33. Disinhibition of a recurrent attractor gates a persistent goal signal for navigation. bioRxiv. 2025. doi:10.1101/2025.10.07.681003.
34. Szi-chieh Yu, J. Alexander Bae, Arie Matsliah, et al. New Synapse Detection in the Whole-Brain Connectome of Drosophila. bioRxiv. 2025. doi:10.1101/2025.07.11.664377.
35. Steven J. Cook, Travis A. Jarrell, Christopher A. Brittin, et al. Whole-animal connectomes of both Caenorhabditis elegans sexes. Nature. 2019. doi:10.1038/s41586-019-1352-7.
36. Cook SJ, Kalinski CA, Hobert O. Neuronal contact predicts connectivity in the C. elegans brain. Current Biology. 2022. doi:10.1016/j.cub.2023.04.071.
37. Daniel K. Witvliet. Global Analyses of Synaptic Remodeling and Wiring Variability of the Developing C. elegans Brain. 2020. Available from: http://hdl.handle.net/1807/103357
38. Xu CS, Januszewski M, Lu Z, Takemura SY, Hayworth KJ, Huang G, et al. A Connectome of the Adult Drosophila Central Brain. bioRxiv (Cold Spring Harbor Laboratory). 2020. doi:10.1101/2020.01.21.911859.
39. Sven Dorkenwald, Claire E. McKellar, Thomas Macrina, et al. FlyWire: online community for whole-brain connectomics. Nature Methods. 2021. doi:10.1038/s41592-021-01330-0.
40. Louis K. Scheffer, C. Shan Xu, Michał Januszewski, et al. A connectome and analysis of the adult Drosophila central brain. eLife. 2020. doi:10.7554/elife.57443.
41. Stuart Berg, Isabella R. Beckett, Marta Costa, et al. Sexual dimorphism in the complete Drosophila male central nervous system connectome. Cell. 2026. doi:10.1016/j.cell.2026.08.015.
42. Alexander Shakeel Bates, Jasper S. Phelps, Minsu Kim, et al. Distributed control circuits across a brain-and-cord connectome. Nature. 2026. doi:10.1038/s41586-026-10735-w.
43. Shin-ya Takemura, Kenneth J. Hayworth, Gary B. Huang, et al. A Connectome of the Male Drosophila Ventral Nerve Cord. bioRxiv. 2023. doi:10.1101/2023.06.05.543757.
44. Tanya Wolff, Mark Eddison, Nan Chen, et al. Cell type-specific driver lines targeting the Drosophila central complex and their use to investigate neuropeptide expression and sleep regulation. eLife. 2025. doi:10.7554/elife.104764.3.
45. Geoffrey W Meissner, Aljoscha Nern, Zachary Dorman, et al. A searchable image resource of Drosophila GAL4 driver expression patterns with single neuron resolution. eLife. 2023. doi:10.7554/elife.80660.
46. Jody Clements, Cristian Goina, Philip M. Hubbard, et al. NeuronBridge: an intuitive web application for neuronal morphology search across large data sets. BMC Bioinformatics. 2024. doi:10.1186/s12859-024-05732-7.
47. László Tirián, Barry J. Dickson. The VT GAL4, LexA, and split-GAL4 driver line collections for targeted expression in the Drosophila nervous system. bioRxiv. 2017. doi:10.1101/198648.
48. Arnim Jenett, Gerald M. Rubin, Teri-T B. Ngo, et al. A GAL4-Driver Line Resource for Drosophila Neurobiology. Cell Reports. 2012. doi:10.1016/j.celrep.2012.09.011.
49. Titova AV, Straw AD. Contradictory behavioral effects of neuronal perturbations on behavioral responses to linearly polarized light in freely walking Drosophila. bioRxiv (Cold Spring Harbor Laboratory). 2024. doi:10.1101/2024.03.15.584848.
50. Brad K. Hulse, Angel Stanoev, Daniel B. Turner-Evans, et al. A rotational velocity estimate constructed through visuomotor competition updates the fly’s neural compass. bioRxiv. 2023. doi:10.1101/2023.09.25.559373.
51. Turner-Evans DB, Jensen KT, Ali S, Paterson T, Sheridan A, Ray RP, et al. The neuroanatomical ultrastructure and function of a biological ring attractor. Neuron. 2019. doi:10.1016/j.neuron.2020.08.006.
52. Winding M, Pedigo BD, Barnes CL, Patsolic HG, Park Y, Kazimiers T, et al. The connectome of an insect brain. Science. 2023. doi:10.1126/science.add9330.
53. Zador A. Impact of Synaptic Unreliability on the Information Transmitted by Spiking Neurons. Journal of Neurophysiology. 1998. doi:10.1152/jn.1998.79.3.1219.
54. Tiago Branco, Kevin Staras. The probability of neurotransmitter release: variability and feedback control at single synapses. Nature reviews. Neuroscience. 2009. doi:10.1038/nrn2634.
55. Calvin Zhang, Charles S. Peskin. Improved signaling as a result of randomness in synaptic vesicle release. Proceedings of the National Academy of Sciences. 2015. doi:10.1073/pnas.1513160112.
56. Pisokas I, Heinze S, Webb B. The head direction circuit of two insect species. eLife. 2019. doi:10.7554/elife.53985.
57. Taube JS. Head direction cells and the neurophysiological basis for a sense of direction. Progress in Neurobiology. 1998. doi:10.1016/s0301-0082(98)00004-5.
58. Yoshida M, Hasselmo ME. Persistent Firing Supported by an Intrinsic Cellular Mechanism in a Component of the Head Direction System. The Journal of Neuroscience. 2009. doi:10.1523/jneurosci.5154-08.2009.
59. Kadjita Asumbisa, Adrien Peyrache, Stuart Trenholm. Flexible cue anchoring strategies enable stable head direction coding in both sighted and blind animals. Nature Communications. 2022. doi:10.1038/s41467-022-33204-0.
60. Michael Hawrylycz, Maryann Elizabeth Martone, Giorgio A. Ascoli, et al. A guide to the BRAIN Initiative Cell Census Network data ecosystem. PLoS Biology. 2023. doi:10.1371/journal.pbio.3002133.
61. Garcia A, Uematsu A, Watanabe A, Watson AM, Monell A, Ropelewski AJ, et al. Toward an integrated framework for a human and mammalian brain cell atlas. Cell. 2026. doi:10.1016/j.cell.2026.10.031.
62. Collaboration across scales: More than the sum of its parts. Cell. 2026. doi:10.1016/j.cell.2026.10.032.
63. Ray PL, Miller JA, Jarecka D, Smith KA, Baker PM, Ng L, et al. A layered standards framework for integrating single-cell and spatial omics data into brain cell atlases. bioRxiv (Cold Spring Harbor Laboratory). 2026. doi:10.64898/2026.04.30.722039.
64. Christos Karaneen, Erik W. Schomburg, Dmitri B. Chklovskii. Reproducibility and model-selection stability in connectome-constrained circuit modeling. bioRxiv. 2026. doi:10.64898/2026.04.18.717873.
65. Pugliese SM, Chou GM, Abe ETT, Turcu D, Lancaster JK, Tuthill JC, et al. Connectome simulations identify a central pattern generator for fly walking. Nature. 2026. doi:10.1038/s41586-026-11195-y.
66. Hao Liu, Xiaojie Zong, Jie Chen, Jianyu Xiong. Cell types set the effective rank of four complete Drosophila connectomes (code, derived matrices and results). Zenodo (CERN European Organization for Nuclear Research). 2026. doi:10.5281/zenodo.22760813.
67. Lee SY, Correia A, Ceffa N, Robbins M, Franco-Barranco D, Zlatic M, et al. Beyond Agreement: Standardizing Crowdsourced Synapse Annotations through Proofreading in EM Connectomics. bioRxiv (Cold Spring Harbor Laboratory). 2025. doi:10.1101/2025.09.26.678851.
