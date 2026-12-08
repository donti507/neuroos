# NeuroOS

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/donti507/neuroos/blob/main/notebooks/NeuroOS_Quickstart.ipynb)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24989279.svg)](https://doi.org/10.5281/zenodo.24989279)

NeuroOS checks whether predictions from trained connectome-constrained models survive a change of connectome reconstruction. Version 0.1 is validated on Drosophila head-direction (compass) rate models; other models run but are labelled EXPERIMENTAL.

---

## Quick Start

```bash
pip install "git+https://github.com/donti507/neuroos"
neuroos fetch-data
neuroos report --source "mcns|neuron|0|0.5" --target fafb --out out/
```

For experimental modules (`NEUROOS_EXPERIMENTAL=1`, off by default), install extras with `pip install "neuroos[full]"`.

## Docker Option

See [docs/REPRODUCE.md](docs/REPRODUCE.md) for full instructions, including prerequisites and running the 46-case parity gate inside the container:

```bash
docker build --build-arg GIT_COMMIT=$(git rev-parse HEAD) -t neuroos .
mkdir -p out && docker run --rm -v "$(pwd)/out:/out" neuroos
```

## Status Labels

Every NeuroOS report section and scientific output carries an explicit epistemic status label:

- **`VERIFIED`**: Recomputed directly from parity-tested reference pipelines within their validated regime (e.g., `wiring_difference` Fix A measurement, `failure_type_simulation` 200-step measurement, `drift_prediction` for clean `noise_level == 0.0` models at `scale <= 0.02`, and `bump_loss_early_warning` for hold-trained `noise_level == 0.5` or `p3_networks.csv` set B models).
- **`EXPERIMENTAL`**: Output evaluated outside its validated regime (with a one-line `reason`) or produced by an experimental module (`NEUROOS_EXPERIMENTAL=1`).
- **`NEGATIVE`**: Hypothesis or diagnostic explicitly falsified or failing its preregistered criterion.
- **`SYNTHETIC_DEMO`**: Synthetic or toy demonstration fixture, not derived from empirical connectome data.

## What NeuroOS Cannot Tell You

- **In-silico result; not biological evidence.** All predictions and simulations are properties of rate-model abstractions constrained by EM connectome graphs and do not establish biological ground truth in vivo.
- **Extrapolation outside validated regimes.** Drift predictions on noisy (`noise_level != 0.0`) or large-perturbation (`scale > 0.02`) networks, and early-warning scores on non-hold-trained models, are marked `EXPERIMENTAL` and can be unreliable (e.g., when few starts have a valid slow subspace).
- **Early-warning vs. settled-ring amplitude disagreement.** Section 3 (`score_p3_bump_loss`) uses the paper's P3 bump-loss label relative to cue offset (frozen model, pooled AUC 0.765, so false alarms are expected), whereas Section 4 uses the settled-ring amplitude check; the two can disagree.
- **Reconstruction coverage.** Results reflect the specific connectome releases and proofreading thresholds (e.g., `mcns v1.0`, `fafb v783`); unmapped neurons or synapse-detection biases outside Fix A depth matching are not modeled.

## How to Cite

If you use NeuroOS, please cite the software (DOI 10.5281/zenodo.24989279)
and the paper (arXiv 2610.29205).

```bibtex
@software{yad_nabila_neuroos_2026,
  title   = {NeuroOS},
  author  = {Yad, M. A. A. and Nabila, N. T.},
  version = {0.1.0},
  year    = {2026},
  url     = {https://github.com/donti507/neuroos}
}

@misc{yad_nabila_2026_arxiv,
  author        = {Yad, M. A. A. and Nabila, N. T.},
  year          = {2026},
  eprint        = {2610.29205},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2610.29205}
}
```

See [AGENTS.md](AGENTS.md) for engineering and epistemic standards and [docs/STATUS.md](docs/STATUS.md) for module status details.
