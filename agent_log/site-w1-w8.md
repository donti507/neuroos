# W1 and W8 — Neuron links and model guide

Acceptance criteria before implementation

- Open dataset-specific neuPrint and FlyWire Codex records in new tabs from the inspector and neuron profiles. Keep root IDs as strings and all destinations in one config.
- Add a navigable model guide with copyable installation, Python and Action examples and links to both interpretation documents.
- Validate the deployed case B JSON, run the site tests, frontend build and desktop/mobile browser checks. Open a PR from site-w1-w8 without merging.

Implementation and checks

- Added site/js/neuron-links.mjs for neuPrint Find Neurons and Codex Cell Info. Updated pages.mjs, workbench.mjs and the Explore, Compare and Neuron pages. Hemibrain uses the external source directly because the site only bundles Male CNS and FlyWire profiles.
- Added own-model.html, own-model.css and copy-code.mjs, linked from every primary menu. Used the Python block from OWN_MODEL.md and the workflow from GITHUB_ACTION.md with inputs checked against action.yml.
- Both public GitHub Pages case B files returned HTTP 200 and parsed as JSON. Activity contains 434 IDs and 200 original and swapped frames. Outcomes contains 200 angles per condition and 64 trial labels. pages.yml already runs neuroos demo-export.
- Added site/tests/model-guide.test.mjs and scripts/check_site_model_browser.py with screenshot upload in ci.yml. Local node --test site/tests/*.test.mjs passed 26 tests. Frontend npm run build passed. Playwright checked the guide clipboard contents, navigation and three profile sources on desktop and mobile. External sign-in screens limit verification to the destination URLs.
