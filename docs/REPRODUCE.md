# Reproducing NeuroOS Results with Docker

This container uses `python:3.12-slim` (CPU only, no PyTorch), installs pinned core dependencies from `requirements-core.txt`, and pins `donti507/chessfly` at commit `c33db9f6fe3d672c89af2d3ddad84c3dc15b976e` inside `references/chessfly`.

## Before you start

1. Install and start **Docker Desktop** (ensure the Docker daemon is running).
2. Open a **normal** (non-admin / non-elevated) terminal.
3. Start in your home directory:
   ```bash
   cd $HOME
   ```

## 1. Build the Image

```bash
docker build --build-arg GIT_COMMIT=$(git rev-parse HEAD) -t neuroos .
```

## 2. Run the Default Robustness Report

By default, the container runs `neuroos report --source "mcns|neuron|0|0.5" --target fafb --out /out` and writes `report.json` and `report.html` to `/out`:

```bash
mkdir -p out
docker run --rm -v "$(pwd)/out:/out" neuroos
```

## 3. Verify the 46-Case Parity Gate Inside the Container

Run under `python -O` (without `assert`, which `-O` strips):

```bash
docker run --rm neuroos python -O -c "
from neuroos.core.adapters import ChessFlyZipAdapter
from neuroos.reproduce.manifest import verify_reference_parity
res = verify_reference_parity(ChessFlyZipAdapter('references'), tolerance_deg=0.05)
if not res['passed'] or res['cases_checked'] != 46 or res.get('bump_loss_cases_checked') != 4 or res.get('bump_loss_passed') is not True:
    raise SystemExit(f'Parity failed: {res}')
print('PARITY OK:', 'cases_checked=', res['cases_checked'], 'bump_loss_cases_checked=', res['bump_loss_cases_checked'], 'max_diff=', res['max_abs_diff_deg'])
"
```
