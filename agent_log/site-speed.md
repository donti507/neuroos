# Home viewer performance

Acceptance criteria before implementation

Measure cold desktop and mobile Slow 4G transfers and first 3D frames against main. Aim below 4 MB to first view and under 3 seconds on desktop. Keep original input data, verify every decoded vertex within 0.05 µm and identical topology. Show the poster then real lightweight geometry before full detail. Move tube work off the UI thread. Use meshopt regions and minified Three.js. Run builds, tests and Playwright, open a PR without merging.

## Implementation and verification

- `site/tools/pack-anatomy.mjs` generates the MCNS display files and counts in `site/data/anatomy`. Run with Node 22+ and gltfpack 1.3.0 on PATH. Source CTSK, OBJ and simulation files are unchanged. Display indices follow tree preorder within each neuron. Each root uses the manifest offset, descendants use signed quantized differences. Directed edges are reconstructed from child counts and orientation flags.
- `site/index.html`, `site/js/preview.mjs` and `menu.mjs` preload the poster and a sampled EPG WebGL line pass. `pages.mjs` reads counts without downloading the activity matrix. `workbench.mjs` loads optional home surfaces on demand. Explore keeps its existing surface load.
- `site/js/{anatomy,data,gzip,scene3d,tube-client,tube-worker}.mjs` decode the bundle and region GLBs, yield during ribbon assembly, and build shared tubes off-thread. The HTML import maps, viewer modules and vendor imports use Three.js r170 minified.
- `node --test site/tests/*.test.mjs` passed 29 tests including `compression.test.mjs`. Maximum Euclidean error across 819,774 source points was 0.0429562 µm. The test maps display vertices back to source indices and verifies all directed edges. Region triangle counts and checksums passed.
- `python scripts/build_site_l4_data.py --check` and `cd frontend && npm run build` passed. Vite reported its chunk size advisory.
- `scripts/check_home_motion.py` waits for the worker. `scripts/check_site_speed.py` captures the preview and full tubes for both viewports. The site CI job uploads screenshots on the site-speed PR.
