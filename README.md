<div align="center">

# 🧠 NeuroOS 

### *Change the connectome. Does your model's prediction survive?*

**Robustness reports for connectome-constrained neural circuit models.**

[![PyPI](https://img.shields.io/pypi/v/neuroos?color=6366f1&label=pip%20install%20neuroos)](https://pypi.org/project/neuroos/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25244688.svg)](https://doi.org/10.5281/zenodo.25244688)
[![CI](https://github.com/donti507/neuroos/actions/workflows/ci.yml/badge.svg)](https://github.com/donti507/neuroos/actions/workflows/ci.yml)
[![Live demo](https://img.shields.io/badge/live%20demo-3D%20brain-22c55e)](https://donti507.github.io/neuroos/)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/donti507/neuroos/blob/main/notebooks/NeuroOS_Quickstart.ipynb)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/donti507/neuroos/blob/main/LICENSE)
[![arXiv](https://img.shields.io/badge/arXiv-2610.29205-b31b1b.svg)](https://arxiv.org/abs/2610.29205)

<a href="https://donti507.github.io/neuroos/explore.html"><img src="https://raw.githubusercontent.com/donti507/neuroos/main/site/assets/hero_front.jpg" alt="Front view of the male CNS compass circuit, rendered in Blender from neuPrint meshes" width="88%"></a>

**[Explore in 3D](https://donti507.github.io/neuroos/explore.html)** · **[Watch the series](https://donti507.github.io/neuroos/videos.html)** · **[Quickstart](#-quickstart-3-commands)** · **[Run your own model](https://donti507.github.io/neuroos/own-model.html)** · **[Cite](#-how-to-cite)**

</div>

---

## 🪰 The problem in one picture

A trained model can give different answers when you replace its wiring with a second connectome reconstruction. NeuroOS keeps the trained model fixed, swaps the wiring between matched neurons and measures how the prediction changes.

In the fly compass demo, a peak of neural activity (the **bump**) represents the fly’s estimated heading. Watch where the two peaks end up.

<div align="center">
<img src="https://raw.githubusercontent.com/donti507/neuroos/main/docs/images/neuroos_demo.gif" alt="The same compass model run with its original wiring and with FlyWire wiring swapped in; the two heading bumps end far apart" width="88%">

<sub><b>Same model, two wirings.</b> The left panel uses the original male CNS wiring. The right uses FlyWire wiring. In <a href="https://donti507.github.io/neuroos/experiments.html">demo case B</a>, the final heading estimates differ by about 108°. This is a simulation result.</sub>
</div>

---

## ⚡ Quickstart (3 commands)

Use **Python 3.11 or newer**. For a browser-only walkthrough, open the [quickstart notebook in Colab](https://colab.research.google.com/github/donti507/neuroos/blob/main/notebooks/NeuroOS_Quickstart.ipynb).

```bash
pip install neuroos
neuroos fetch-data          # pinned reference networks from the paper (one time)
neuroos report --source "mcns|neuron|0|0.0" --target fafb --out out_first
```

Open `out_first/report.html` to read your report or use `out_first/report.json` for analysis. Add `--pdf` to the report command for a PDF. To see the same wiring swap in the browser, select **case B** in [Experiments](https://donti507.github.io/neuroos/experiments.html).

**How to read this example.** The drift prediction is `VERIFIED` for this network and perturbation scale. The bump-loss warning is `EXPERIMENTAL` because the network falls outside the warning’s validated range. Each section has its own label.

<details>
<summary><b>🐳 Reproduce the reference checks with Docker</b></summary>

```bash
# From the root of a cloned NeuroOS repository
docker build --build-arg GIT_COMMIT=$(git rev-parse HEAD) -t neuroos .
mkdir -p out && docker run --rm -v "$(pwd)/out:/out" neuroos
```

The [reproduction guide](https://github.com/donti507/neuroos/blob/main/docs/REPRODUCE.md) includes the command to run the 46-case parity check.
</details>

<details>
<summary><b>🎬 Export the data behind the 3D demo</b></summary>

```bash
neuroos demo-export --out demo_data
```

Writes per-neuron activity, bump angles, failure types, changed edges and reports for 3 cases, plus a SHA-256 manifest (~5 MB).
</details>

---

## 📊 The four sections of a compass report

| # | Section | Question it answers | Trust label |
|:-:|---|---|---|
| 1 | **Wiring difference** | How different is the circuit between the two connectomes? | 🟢 `VERIFIED` |
| 2 | **Drift prediction** | How far will the heading estimate drift with the new wiring? | 🟢 `VERIFIED`, in its validated range |
| 3 | **Bump-loss early warning** | Which starting states are at risk of losing the bump? | 🟢 `VERIFIED` in range, otherwise 🟡 `EXPERIMENTAL` + reason |
| 4 | **Failure type** | Does it stay intact, drift, collapse, or run away? | 🟢 `VERIFIED` |

### 🏷️ How to interpret the labels

| Label | Meaning |
|---|---|
| 🟢 **`VERIFIED`** | Recomputed from parity-tested pipelines **inside** the regime where it was validated |
| 🟡 **`EXPERIMENTAL`** | Outside the validated regime: shown, but with a one-line reason why you should be careful |
| 🔴 **`NEGATIVE`** | A hypothesis that was tested and **failed**. We report it anyway. |
| ⚪ **`SYNTHETIC_DEMO`** | Toy or synthetic fixture, not real connectome data |

> **Validation scope.** For the trained compass rate model, drift prediction requires `noise = 0.0` and `scale ≤ 0.02`. Bump-loss early warning requires `noise = 0.5` or a network in set B of `p3_networks.csv`. That network set is separate from the demo’s case B.

---

## Use your own data or model

**Compare two circuits.** Start with two CSV or Parquet edge lists containing `pre`, `post` and `weight`. The following example matches neurons by ID.

```bash
neuroos compare --a circuit_a/edges.csv --b circuit_b/edges.csv --match-by id --out comparison --pdf
```

If IDs differ, replace `--match-by id` with `--map map.csv` using columns `a_id,b_id`. Check the unmatched neurons before interpreting differences. The [circuit guide](https://github.com/donti507/neuroos/blob/main/docs/OWN_CIRCUIT.md) also covers matching by type and instance, neuPrint queries and local FlyWire files.

**Test your simulator.** Wrap it as `simulate(circuit, seed)` returning a dictionary of neuron IDs and firing rates in Hz. Pass it to `neuroos.models.api.check` to compare matched rates and active neurons across trials. Try the [synthetic Colab example](https://colab.research.google.com/github/donti507/neuroos/blob/main/notebooks/NeuroOS_Own_Model_Quickstart.ipynb) or follow the [Python API guide](https://github.com/donti507/neuroos/blob/main/docs/OWN_MODEL.md).

| Task | Where to start |
|---|---|
| Introduce controlled wiring errors | Run `neuroos perturb --help` for edge dropout, weight noise and other perturbations. See the [empirical calibration](https://github.com/donti507/neuroos/blob/main/docs/CALIBRATION.md) for how reconstruction thresholds affect edge survival. |
| Compare spiking simulations | Install `neuroos[lif]` and follow the [Shiu model adapter guide](https://github.com/donti507/neuroos/blob/main/docs/OWN_MODEL.md) for `neuroos fetch-shiu` and `neuroos lif-compare`. |
| Run checks on pull requests | The [reusable GitHub Action](https://github.com/donti507/neuroos/blob/main/docs/GITHUB_ACTION.md) runs comparisons or reports and uploads the output files. |

Custom circuit comparisons, model checks and spiking results are `EXPERIMENTAL`. The compass validation ranges apply only to the compass report.

## 🧪 Whole-brain results

**`EXPERIMENTAL` · In silico.** In the Shiu et al. (2024) spiking model, randomly removing synapses reduced the simulated MN9 response to sugar stimulation. Rescaling the remaining weights to compensate for lost input kept the response near baseline even at 50% loss. A separate test found that reversing the predicted transmitter sign of one neuron, DNge031, changed the response by about half.

[Explore the results](https://donti507.github.io/neuroos/results.html) · [Read the methods and tables](https://github.com/donti507/neuroos/blob/main/docs/L4_RESULTS.md) · [Inspect the underlying reports](https://github.com/donti507/neuroos/tree/main/results/l4_shiu)

## 🔬 How the compass experiment works

```mermaid
flowchart LR
    A["🧬 Connectome A<br/>(e.g. male CNS)"] --> M["🧠 Trained circuit model<br/>rate RNN, 434 neurons"]
    B["🧬 Connectome B<br/>(e.g. FlyWire)"] --> S["🔀 Swap wiring<br/>(neuron-matched)"]
    M --> S
    S --> R["▶️ Re-run 200 steps<br/>× 64 start headings"]
    M --> R
    R --> C["📏 Compare<br/>drift · bump loss · failure type"]
    C --> L["🏷️ Label each section<br/>VERIFIED / EXPERIMENTAL"]
    L --> O["📄 report.html + report.json"]
```

The model is the head-direction ("compass") circuit of *Drosophila*: EPG, PEG, PEN, Delta7 and ring (ER) neurons,
all mapped to **real, traceable neurons** in public connectomes.

---

## 🌐 Explore NeuroOS in your browser

[Open the live demo](https://donti507.github.io/neuroos/). The home page shows a Blender render, then a rotating preview while the detailed circuit loads. You can drag to inspect the circuit or pause rotation.

| Page | What to try |
|---|---|
| [Explore 3D](https://donti507.github.io/neuroos/explore.html) | Filter the 434 male CNS neurons by family. Switch between Smooth and Surface, then select a neuron and zoom in to inspect its neuPrint mesh. |
| [Compare anatomy](https://donti507.github.io/neuroos/compare.html) | Inspect male CNS and FlyWire in their own coordinate systems. Follow a neuron ID to neuPrint or FlyWire Codex. |
| [Experiments](https://donti507.github.io/neuroos/experiments.html) | Play a wiring swap, compare the two heading estimates, then inspect the failure grid and changed connections. |
| [Data](https://donti507.github.io/neuroos/data.html) | Inspect the anatomy manifests and download activity traces, wiring differences and reports. |
| [Videos](https://donti507.github.io/neuroos/videos.html) and [Gallery](https://donti507.github.io/neuroos/gallery.html) | Watch Parts 1–3 of the NeuroOS series or view the Blender turntable of the compass circuit. |

---

## Reproducibility and limits

The [CI workflow](https://github.com/donti507/neuroos/actions/workflows/ci.yml) checks 46 reference cases against the published pipeline. The [Docker guide](https://github.com/donti507/neuroos/blob/main/docs/REPRODUCE.md) identifies the pinned ChessFly revision and shows how to repeat the checks. See the [changelog](https://github.com/donti507/neuroos/blob/main/CHANGELOG.md) for release history and independent reproduction of the original release.

- **Biological interpretation.** The reports describe simulated models. Establishing what happens in living flies requires experimental evidence.
- **Prediction limits.** Even within the validated range, an early warning can produce false alarms. Check the section label and any accompanying reason before using a prediction.
- **Reconstruction coverage.** Unmatched neurons and differences in synapse detection can affect comparisons. Review the mapping and reconstruction thresholds alongside the report.

---

## 📖 How to cite

If NeuroOS helps your work, please cite **both** the software and the paper:

```bibtex
@software{yad_nabila_neuroos_2026,
  title   = {NeuroOS},
  author  = {Yad, M. A. A. and Nabila, N. T.},
  version = {0.2.0},
  year    = {2026},
  doi     = {10.5281/zenodo.25244688},
  url     = {https://github.com/donti507/neuroos}
}

@misc{yad_nabila_2026_arxiv,
  title         = {Connectome-Constrained Circuit Modeling and Cross-Reconstruction Robustness},
  author        = {Yad, M. A. A. and Nabila, N. T.},
  year          = {2026},
  eprint        = {2610.29205},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2610.29205}
}
```

## 🙏 Data credits

- **Male CNS connectome:** FlyEM Project Team (HHMI Janelia), Cambridge Connectomics Group, Google Research. CC BY 4.0. [male-cns.janelia.org](https://male-cns.janelia.org)
- **FlyWire (FAFB v783):** Dorkenwald et al. 2024 and Schlegel et al. 2024, *Nature*. CC BY 4.0.
- **hemibrain:** Scheffer et al. 2020, *eLife*. **BANC:** Bates et al. 2025.
- 3D rendering with [three.js](https://threejs.org) (MIT).

---

<div align="center">

**Built to make connectome models honest.** ⭐ *Star the repo if you think every model should come with a robustness report.*

[AGENTS.md](https://github.com/donti507/neuroos/blob/main/AGENTS.md) · engineering and epistemic standards  ·  [docs/STATUS.md](https://github.com/donti507/neuroos/blob/main/docs/STATUS.md) · module status

</div>
