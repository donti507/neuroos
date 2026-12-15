# Changelog

## 0.2.0 (2026-12-15)
Status of all new scientific outputs: EXPERIMENTAL.

- **Shiu et al. (2024) whole-brain robustness (L4).** `scripts/l4_shiu_robustness.py` runs the Shiu LIF model (pinned commit) under connectome-error models with paired seeds and TOST / minimal-effect / Benjamini–Hochberg verdicts. Modes: `--only conditions | sweep | rescaled | nt_scan`, with `--scan-ids` for replication.
- **Results committed.** `results/l4_shiu/` holds the Kaggle reports with SHA-256 sums; `docs/L4_RESULTS.md` is generated from them by `scripts/summarize_l4_results.py` (CI checks it is up to date).
- **Error models.** Binomial synapse thinning with optional 1/p rescaling; per-neuron transmitter-label errors informed by Eckstein et al. (2024) that change sign only across the excitatory/inhibitory boundary; empirical cross-individual survival curve with Wilson intervals and type-label transfer.
- **Fixes.** Shiu adapter now calls `run_exp` with `params` and Brian2 units, runs trials in parallel, filters stimulus IDs absent from the connectome, and writes integer `*_Index` columns. The earlier per-edge transmitter flip model was replaced (its results are marked superseded).
- **Site.** New Results page (`site/results.html`) built from the committed reports; FlyWire / neuPrint links.
- **Packaging.** README images and links are absolute so they render on PyPI; version fallbacks read `neuroos.__version__`.

## 0.1.1 (2026-12-10)
- Use `README.md` as the PyPI package README and update the package description to reflect verified robustness reporting (removing unverified causal probing and proofreading prioritization claims).
- Added generic lab circuit comparison (`neuroos compare`, `neuroos fetch-circuit`), connectome-error perturbations (`neuroos perturb`), citable PDF reports (`--pdf`), reusable GitHub Action (`action.yml`), and generic model checking (`neuroos.models.api.check`, `neuroos lif-compare`).

## 0.1.0 (2026-12-09)
- Initial PyPI-ready release with 4-section robustness reports (`neuroos report`), 46-case parity gate, and Zenodo DOI `10.5281/zenodo.24989279`.
