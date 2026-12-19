# NeuroOS README refresh

Acceptance criteria before editing

Audit the root README against main, published site content, CLI, project metadata and guides. Replace obsolete roadmap items with working entry points, keep validation boundaries explicit, and check links, commands and relevant tests. Limit changes to documentation and this session log.

## Changes and verification

Updated `README.md` against main e54e92f, the changelog, package metadata, citation file, CLI, guides, report generator and static site. Replaced the outdated roadmap with the circuit, simulator, perturbation, spiking and automation workflows. Linked the current viewer, media, results and model resources. No runtime or data changes.

- Ran the README `neuroos report` command with existing pinned data in a separate output directory. Checked HTML and JSON, section labels and the warning reason. Recomputed the case B angular separation from the exported angle traces.
- Ran `neuroos compare` with the README options on two small temporary CSV fixtures. Verified HTML, JSON and PDF output.
- `python -O -m pytest -q tests/test_own_model.py tests/test_own_circuit.py tests/test_report_pdf.py tests/test_perturb.py -m 'not slow and not local_data'` passed 16 tests, with one deselected.
- Checked 26 unique repository, Pages, workflow and notebook targets against tracked files, plus heading anchors, the citation version and the number of live videos.
- `python -m pip wheel . --no-deps` built successfully. Verified the full Markdown in the wheel metadata. `git diff --check` passed.
