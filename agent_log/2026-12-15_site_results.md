# Results page
Goal: present traceable L4 in-silico findings on the existing demo site.
Acceptance criteria: generated JSON, source isolation, chart and tables, responsive navigation, freshness check, build/tests, desktop/mobile browser screenshots, unmerged PR.
Changes: generator, generated JSON, page, styles, navigation, data tests, browser smoke test and CI job.
Verification commands: python scripts/build_site_l4_data.py --check; node --test site/tests/*.test.mjs; npm run build (frontend); python scripts/check_site_results_browser.py (with site served on port 8765).
Outcome: source reports inspected; browser/build/regression verification delegated to PR CI because the local execution environment cannot clone the repository. No scientific source reports or reference directories changed.

Visual review of the initial Playwright screenshots found crowded mobile x-axis labels. Thinned labels based on available plot space while retaining all measured points and exact table values; added a browser overlap assertion.
