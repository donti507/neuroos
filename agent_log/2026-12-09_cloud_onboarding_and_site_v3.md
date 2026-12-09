# NeuroOS cloud setup and static site

## Acceptance criteria

- Prepare the Python development workflow, verify the reference data and CLI report, and save reproducible environment setup instructions.
- Deliver the requested Pages routes with data-backed values, layouts from the Stitch designs, local compiled styles, and checks for forbidden placeholders and findings provenance.
- Verify the static site at desktop and mobile widths and open a PR on the requested branch.

## Changes

- Added the static pages and their shared layout, data loading, neuron inspector, charts, and 3D workbench in `site/`.
- Added the findings data and site tests. The Pages workflow runs the tests after exporting the demo inputs.
- The optional mesh hook reads `site/data/anatomy/mcns/meshes/manifest.json`. Its `meshes` array takes objects with a Male CNS body ID in `id` and a relative GLB filename in `file`. Mesh coordinates use the native micrometer space from the anatomy manifest. Skeleton lines remain available for neurons without a mesh.
- Compiled `site/styles/app.css` using Tailwind CLI 4.1.18 with `-i site/styles/tailwind.css -o site/styles/app.css --minify`. GitHub Pages serves the committed result.

## Verification

- Built the React workbench with `npm ci` and `npm run build`. FastAPI served the frontend, its JavaScript asset, health, and FAFB metadata.
- Ran `.venv/bin/python -O -m pytest -m "not slow and not experimental and not local_data"` with BLAS and OpenMP threads limited to one. 80 passed and 40 were deselected.
- Verified the public reference SHA-256 manifest and the documented 46-case parity gate, including four bump-loss cases. The CLI produced nonempty JSON and HTML reports.
- Exported cases with `.venv/bin/neuroos demo-export --references-dir references --out site/data/demo`. All seven tests passed with `node --test site/tests/*.test.mjs`.
- Chromium verified all named pages at 1440 and 390 CSS pixels and captured the desktop and mobile routes. Laptop frame rate requires a hardware measurement.
