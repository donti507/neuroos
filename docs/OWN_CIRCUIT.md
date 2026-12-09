# Comparing Your Own Circuit Across Connectomes

Compare any lab-supplied circuit between two connectome reconstructions (`report.json` and `report.html`).

## 5-Line Example

```bash
pip install "neuroos[connectome]"
export NEUPRINT_APPLICATION_CREDENTIALS="<your-neuprint-token>"
neuroos fetch-circuit --source neuprint --dataset male-cns:v1.0 --types "MBON.*" --out circuit_a/
neuroos fetch-circuit --source neuprint --dataset hemibrain:v1.2.1 --types "MBON.*" --out circuit_b/
neuroos compare --a circuit_a/edges.csv --b circuit_b/edges.csv --out compare_out/
```

## Input Format

- **Edges** (`.csv` or `.parquet`): required columns `pre`, `post`, `weight`; optional `sign` (`-1` or `+1`) and `neurotransmitter`.
- **Neurons** (optional `.csv` or `.parquet`): `id`, `type`, `instance`.

## Neuron Matching

- **By ID** (default when IDs overlap) or `--match-by id`
- **By type + instance**: `--match-by type_instance` (only unique `1-to-1` pairs are matched; ambiguous or missing neurons are reported under `unmatched_a` / `unmatched_b`, never silently dropped)
- **Explicit mapping**: `--map map.csv` with columns `a_id,b_id`

## Local FlyWire Files

```bash
neuroos fetch-circuit --source flywire-file --file flywire_v783_edges.feather --types "MBON.*" --out flywire_mbon/
```

## Epistemic Status

Generic circuit comparisons are labelled **`EXPERIMENTAL`** because no validated noise floor or robustness threshold exists for arbitrary user-supplied circuits.
