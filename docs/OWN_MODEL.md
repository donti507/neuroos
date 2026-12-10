# Testing Your Own Model Across Connectomes

Any lab can test its own simulation model with `neuroos.models.api.check` by wrapping it in a function `simulate(circuit, seed) -> dict[str, float]` returning `{neuron_id: rate_Hz}`.

## Quick Python Example

```python
from neuroos.models.api import check

report = check(
    simulate,
    circuit_a,
    circuit_b,
    mapping="map.csv",
    n_trials=3,
    seeds=[0, 1, 2],
    key_neurons={"MN9": "720575940660219265"},
    out_dir="out_model/",
    pdf=True,
)
```

## Identity Mapping & Possible Relabels

- NeuroOS matches neurons between `circuit_a` and `circuit_b` by exact `id` or via an explicit `map.csv`.
- Unmatched neurons are **never** treated as changed behaviour; they are excluded from matched rate correlation and active-set Jaccard (`> 1 Hz`) and reported separately.
- An **`EXPERIMENTAL`** `possible_relabels` table pairs unmatched neurons in A and B with near-identical firing rates using sorted-rate matching and a two-sample KS test.

## Shiu et al. (2024) Whole-Brain LIF Adapter (Brian2)

NeuroOS wraps [`philshiu/Drosophila_brain_model`](https://github.com/philshiu/Drosophila_brain_model) without vendoring it:

```bash
pip install "neuroos[lif]"
neuroos fetch-shiu
neuroos lif-compare \
  --a-comp data/a_completeness.csv --a-conn data/a_connectivity.parquet \
  --b-comp data/b_completeness.csv --b-conn data/b_connectivity.parquet \
  --stim ids.txt --r-poi 150 --trials 30 --key MN9=720575940660219265 --out out_lif/
```

Each trial runs in a fresh subprocess to avoid Brian2 memory growth. Outputs are labelled **`EXPERIMENTAL`** because no validated robustness range exists for spiking LIF models yet.
