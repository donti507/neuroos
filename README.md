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

<img src="https://raw.githubusercontent.com/donti507/neuroos/main/docs/images/neuroos_hero.png" alt="434 real male-CNS compass neurons in 3D, with the EB, PB, FB and NO brain regions" width="88%">

**[🌐 Open the live 3D demo](https://donti507.github.io/neuroos/)** · **[⚡ Quickstart](#-quickstart-3-commands)** · **[📊 What you get](#-what-you-get-a-4-part-robustness-report)** · **[📖 Cite](#-how-to-cite)**

</div>

---

## 🪰 The problem in one picture

Every connectome is a **reconstruction**: different flies, different labs, different proofreading.
If you build a model on one connectome, **would it predict the same thing on another?**

<div align="center">
<img src="https://raw.githubusercontent.com/donti507/neuroos/main/docs/images/neuroos_demo.gif" alt="The same compass model run with its original wiring and with FlyWire wiring swapped in; the two heading bumps end far apart" width="88%">

<sub><b>Same model, two wirings.</b> Left: original male-CNS wiring. Right: FlyWire wiring swapped in.
In demo case B the heading bump ends ~108° away. <i>Numbers are computed live by <code>neuroos demo-export</code>, not hard-coded.</i></sub>
</div>

**NeuroOS answers that question with a report, not a guess:**
it swaps the wiring, re-runs the model, measures what changed, and **labels every number with how much you should trust it.**

---

## ⚡ Quickstart (3 commands)

```bash
pip install neuroos
neuroos fetch-data          # pinned reference networks from the paper (one time)
neuroos report --source "mcns|neuron|0|0.0" --target fafb --out out_first
```

Open `out_first/report.html` in your browser. That's it. 🎉

<details>
<summary><b>🐳 Prefer Docker? (bit-for-bit reproducible)</b></summary>

```bash
docker build --build-arg GIT_COMMIT=$(git rev-parse HEAD) -t neuroos .
mkdir -p out && docker run --rm -v "$(pwd)/out:/out" neuroos
```

Full guide, including the 46-case parity gate: [docs/REPRODUCE.md](https://github.com/donti507/neuroos/blob/main/docs/REPRODUCE.md).
</details>

<details>
<summary><b>🎬 Export the data behind the 3D demo</b></summary>

```bash
neuroos demo-export --out demo_data
```

Writes per-neuron activity, bump angles, failure types, changed edges and reports for 3 cases, plus a SHA-256 manifest (~5 MB).
</details>

---

## 📊 What you get: a 4-part robustness report

| # | Section | Question it answers | Trust label |
|:-:|---|---|---|
| 1 | **Wiring difference** | How different is the circuit between the two connectomes? | 🟢 `VERIFIED` |
| 2 | **Drift prediction** | How far will the heading estimate drift with the new wiring? | 🟢 `VERIFIED`, in its validated range |
| 3 | **Bump-loss early warning** | Which starting states are at risk of losing the bump? | 🟢 `VERIFIED` in range, otherwise 🟡 `EXPERIMENTAL` + reason |
| 4 | **Failure type** | Does it stay intact, drift, collapse, or run away? | 🟢 `VERIFIED` |

### 🏷️ Every number carries a trust label

| Label | Meaning |
|---|---|
| 🟢 **`VERIFIED`** | Recomputed from parity-tested pipelines **inside** the regime where it was validated |
| 🟡 **`EXPERIMENTAL`** | Outside the validated regime: shown, but with a one-line reason why you should be careful |
| 🔴 **`NEGATIVE`** | A hypothesis that was tested and **failed**. We report it anyway. |
| ⚪ **`SYNTHETIC_DEMO`** | Toy or synthetic fixture, not real connectome data |

> **Validated ranges (v0.1):** drift prediction: clean networks (`noise = 0.0`) and small perturbations (`scale ≤ 0.02`).
> Early warning: noise-trained networks (`noise = 0.5`) or set B networks. Outside these, NeuroOS still runs, but says so.

---

## 🧪 Whole-brain result: Shiu et al. (2024) under connectome error

EXPERIMENTAL, in-silico. In the Shiu whole-brain model (FlyWire v783, sugar → MN9), random synapse loss acts through total input: with the remaining weights rescaled, the MN9 response holds even at 50% loss. Transmitter-label errors matter more: inverting the label of one low-confidence neuron (DNge031) changes MN9 by about half in every draw. Numbers, methods and raw reports: [docs/L4_RESULTS.md](https://github.com/donti507/neuroos/blob/main/docs/L4_RESULTS.md) · [Results page](https://donti507.github.io/neuroos/results.html).

## 🔬 How it works

```mermaid
flowchart LR
    A["🧬 Connectome A<br/>(e.g. male CNS)"] --> M["🧠 Trained circuit model<br/>rate RNN, 434 neurons"]
    B["🧬 Connectome B<br/>(e.g. FlyWire)"] --> S["🔀 Swap wiring<br/>(neuron-matched)"]
    M --> S
    S --> R["▶️ Re-run 200 steps<br/>× 64 start headings"]
    M --> R
    R --> C["📏 Compare<br/>drift · bump loss · failure type"]
    C --> L["🏷️ Label every number<br/>VERIFIED / EXPERIMENTAL / NEGATIVE"]
    L --> O["📄 report.html + report.json"]
```

The model is the head-direction ("compass") circuit of *Drosophila*: EPG, PEG, PEN, Delta7 and ring (ER) neurons,
all mapped to **real, traceable neurons** in public connectomes.

---

## 🌐 The live 3D demo

**👉 [donti507.github.io/neuroos](https://donti507.github.io/neuroos/)**. No install; it runs in your browser.

- 🧠 **434 real male-CNS neurons** in 3D, with the EB / PB / FB / NO brain regions
- ⚖️ **Side by side:** original wiring vs. FlyWire wiring swapped in, on a 200-step timeline
- 🧭 **Compass dials:** watch the two heading estimates separate
- 🟨 **Failure grid:** 64 starting headings, coloured intact / drift / collapse / runaway
- 🔴🔵 **Wiring diff:** the 200 connections that changed most
- 🪪 **Report cards** with trust labels
- 🪰 **The other fly:** FlyWire anatomy in its own space (never overlaid: different coordinate systems)

> 💡 *Fun fact from the data:* two different flies (male CNS and hemibrain) have **exactly the same** compass neuron counts:
> 46 EPG, 42 Delta7, 22 PEN_b, 20 PEN_a, 18 PEG, 4 EPGt. The wiring differs, and that is what NeuroOS measures.

---

## ✅ Why you can trust it

| | |
|---|---|
| 🔁 **Reproduces the paper** | 46-case parity gate against the published reference pipeline, in CI |
| 👥 **Outsider-verified** | An independent person rebuilt it from scratch with Docker and got identical numbers |
| 📌 **Pinned everything** | Reference data pinned to a git commit; SHA-256 checksums on every file |
| 🚫 **No hard-coded results** | Every number is computed from inputs or a live model run |
| 🧪 **Honest negatives** | Failed hypotheses are labelled `NEGATIVE`, not hidden |

---

## ⚠️ What NeuroOS cannot tell you

- **In-silico, not biology.** These are properties of rate models constrained by EM connectomes, not measurements from real flies.
- **v0.1 is validated on compass rate models only.** Other models run, but are labelled `EXPERIMENTAL`.
- **Outside validated ranges,** predictions can be unreliable, and the report says so.
- **Early warning is imperfect** (pooled AUC 0.765 in the paper): expect false alarms.
- **Reconstruction coverage matters.** Unmapped neurons and synapse-detection biases are not modelled.

---

## 🗺️ Roadmap

| | Milestone | Status |
|:-:|---|---|
| ✅ | v0.1: reports, Docker, PyPI, DOI, outsider reproduction | **Released** |
| ✅ | 3D interactive demo website | **Live** |
| 🔨 | **Spiking (LIF) adapter + whole-brain pilot:** *is a published whole-brain result robust to the connectome version?* | In progress |
| 🔜 | Bring your own circuit: any edge list, any neuPrint / FlyWire cell types | Planned |
| 🔜 | Bring your own model: `simulate(W) → result` | Planned |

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
