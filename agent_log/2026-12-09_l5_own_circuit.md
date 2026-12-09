# Session Log: L5 Own Circuit (`l5-own-circuit`)

## Goal
Enable any lab to load their own circuit from CSV/Parquet, match neurons between two connectomes, compare wiring differences with explicit `EXPERIMENTAL` status, fetch circuits from neuPrint or FlyWire local files, and document the workflow.

## Acceptance Criteria
1. `src/neuroos/core/circuit.py` loads edges from CSV/Parquet (`pre`, `post`, `weight`, optional `sign`, optional `neurotransmitter`) and optional neurons table (`id`, `type`, `instance`), validating inputs with named exceptions (zero `assert` statements).
2. Neuron matching supports matching by `id`, explicit `map.csv`, or `type+instance`, and explicitly reports unmatched neurons without silently dropping them.
3. `neuroos compare --a edges_a.csv --b edges_b.csv [--map map.csv] --out DIR` generates `report.json` and `report.html` with weight correlation, edge Jaccard, normalised Frobenius difference, per-type changes, unmatched counts, and `EXPERIMENTAL` status explaining there is no validated floor for new circuits.
4. `neuroos fetch-circuit` supports `--source neuprint --dataset <male-cns:v1.0|hemibrain:v1.2.1|manc> --types <regex> --out DIR` (using `NEUPRINT_APPLICATION_CREDENTIALS` only, never written to disk/logs, optional extra `neuroos[connectome]`) and `--source flywire-file --file <feather/csv> --out DIR`.
5. `tests/test_own_circuit.py` tests tiny synthetic graphs (`SYNTHETIC_DEMO`) against hand-computed closed forms, mocks neuPrint (no network), and passes under `python -O`.
6. `docs/OWN_CIRCUIT.md` provides a concise 5-line example and workflow guide.

## Files Changed
- `src/neuroos/core/circuit.py`
- `src/neuroos/core/fetch_circuit.py`
- `src/neuroos/core/__init__.py`
- `src/neuroos/report/compare.py`
- `src/neuroos/report/__init__.py`
- `src/neuroos/cli.py`
- `pyproject.toml`
- `tests/test_own_circuit.py`
- `docs/OWN_CIRCUIT.md`

## Verification Commands & Outcomes
- `.venv/bin/python -O -m pytest tests/test_own_circuit.py`: `5 passed` in 1.53s.
