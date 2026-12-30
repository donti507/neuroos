# Nested audit pilot

## G0 — SYNTHETIC_DEMO, numerical gate PASS

All 54 applicable false-robust rates met the 6.462% pointwise threshold across 90 cells × 2,000 independent replays. The maximum was 30/2,000 in cell 65 (Wilson 95% interval 1.05–2.13%). The maximum false-fragile rate was 31/2,000 in cell 63 (1.09–2.19%). Decision coverage ranged from 0.7% to 100%. The precomputed 36 million graph prefixes include 369,034 exact margin cases and 369,268 unresolved inner classifications, including prefixes beyond stopping.

This gate cannot establish the proof. Wilson intervals are marginal, with no simultaneous guarantee across cells or methods. Rare decisions yield unstable conditional cost medians. Exact equality precludes either conclusion about theta. Human review of the frozen proof is outstanding.

Median across cells of relative savings in median calls among decisions was 92.78% against uniform full allocation and 93.11% against naive plug-in betting. The latter is descriptive only. A 16-trial midpoint can misclassify even at the boundary, so plug-in baselines cannot certify synthetic savings. The known symmetric two-point noise support is particularly favorable to early resolution. Synthetic draws took 45.42 s including all replays and serialization.

## G1 — EXPERIMENTAL, FAIL

The target is the fraction in each frozen 200-graph bank. No generalization to an unknown wiring distribution is warranted. Independent compensated summation agreed on all 2,400 threshold labels. No graph mean landed exactly on its margin. Cell 2 has theta = epsilon = 0.1 and one erroneous fragile decision in 500. No false robust decisions occurred. Even 0/500 has a pointwise Wilson upper limit of 0.76%, above the per-direction budget. Replays share a fixed bank and paired streams across methods. They provide no independent biological replicates.

The table reports median paired heading calls among decisions and decision coverage. Each visit uses a fresh permutation. The naive method uses the exact full-bank-row indicator. Its simple betting process and the fixed exact binomial test qualify. Wald's two simple hypotheses do not control the composite boundary risk.

|Cell|Bank theta|Nested calls|Naive calls|Nested coverage|Naive coverage|Fixed coverage|
|---|---:|---:|---:|---:|---:|---:|
|0|.220|1598.5|1600|.112|.112|.972|
|1|.120|251|256|.002|.002|.026|
|2|.100|1792|1792|.002|.002|0|
|3|.095|—|—|0|0|.002|
|4|.080|—|—|0|0|.016|
|5|.080|10560|11776|.004|.008|.028|
|6|.160|832|832|.010|.010|.374|
|7|.285|2359|2304|.570|.576|1|
|8|.110|—|—|0|0|.004|
|9|.130|509|512|.004|.004|.084|
|10|.285|2621.5|2624|.612|.622|1|
|11|.195|917|960|.058|.058|.844|

Against naive betting the range was −2.39% to 10.33% savings, with three undefined comparisons. All nine missed 25%. Median savings across those cells were 0.095%. The fixed method takes 12,800 calls, but coverage loss exceeds five points in several cells. For example, cell 0 loses 86 points. No favorable comparison rescues the gate.

Calibration used 16,128 simulated headings in 10.70 s. Evaluation used 154,368 in 131.03 s. Both include one deterministic baseline per cell. Total generation cost was 170,496 headings, 2,664 batched simulator invocations and 141.73 s. All methods shared that expense. Rate replay added 1.89 s vectorized. The separate timing verification measured 21.59 s summed across 54,000 method runs excluding I/O and sampling. It evaluated through the recorded stopping graph, vectorizing all 64 stored values within a visit. In cell 7 median decision computation was 179.5 microseconds versus 70.5 for naive. Nested was slower in all nine comparable cells. CPU contention and vectorization limit interpretation. These are offline timings. No online simulator speedup was measured. Counterfactual heading calls including abstentions were 69,401,395 nested and 70,255,808 naive, with deterministic baselines reused.

## Reproduction and files

Use Python 3.12 with the repository core constraints and editable install, from repository root. Run in a disposable copy to preserve archived timings. The external data directory must contain the pinned CLI fixture. See the analysis plan and manifest for the plan commit, hash and margin hash.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python scripts/nested_bank.py calibrate /workspace/neuroos-data >results/nested_v1/calibration.json
tail -n +2 analysis_plans/nested_audit_v1.manifest | sha256sum -c -
python scripts/nested_bank.py evaluate /workspace/neuroos-data >results/nested_v1/evaluation.json
python scripts/nested_replay.py synthetic
python scripts/nested_replay.py rate
python scripts/nested_summary.py
python scripts/nested_timing.py
```

Calibration and evaluation JSON list network, seed and jitter in cell order. NPY banks store paired losses by cell, graph and heading. Synthetic parameters are epsilon, theta multiplier, SD ratio and near mass. Method JSON triples are estimate and Wilson bounds, with null for inapplicable errors. NPZ arrays contain decision (−1 robust, 0 inconclusive, +1 fragile), graph count and charged heading calls per replay. CSV files report differences on paired streams and eligibility. The calls_only flag addresses the call and coverage criteria alone. Timing NPY axes are cell, replay and method in script order. Batch method seconds in JSON exclude common preparation. The random budget ablation randomizes the cap while retaining early stopping.
