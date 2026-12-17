# Clean neuPrint surfaces and Blender media

Acceptance criteria before implementation

- Keep the anatomical world transform and require over 90% box IoU for all 434 LOD 3 pairs and for 14507 against the initial coarse view.
- Remove old spike-specific rejection, HD substitution and obsolete processing metadata.
- Show the new hero until the first frame and fade it out. Include the captioned looping gallery turntable.
- Test the build, geometry and desktop/mobile home, close-up and gallery views. Leave the PR open.

Changes and verification

- scene3d.mjs, ultra-alignment.mjs and workbench.mjs now use the shared anatomical group and the clean manifest. Removed edge heuristics, HD substitution and the special 14507 override display. The pre-existing non-ultra loader remains available for datasets without an ultra manifest.
- The initial low-resolution mesh differs from the new LOD 3 reference. Compare all 434 decoded ultra geometries with the matching LOD 3 geometry, and keep the additional original 14507 check. The minimum measured LOD 3 IoU was 0.99907. The initial 14507 IoU was 0.96780.
- Updated index.html, gallery.html and ultra.css for the Blender assets. Both files were absent at 4d11bca. The browser check reports absent assets and records fallback views. When supplied it checks image decode and video playback.
- Updated ultra tests, browser scripts and CI capture on meshes-clean. Ran node --test site/tests/*.test.mjs (22 passed) and npm run build in frontend (passed).

The initial browser job passed on both viewports. Reviewed the eight screenshots, including the zoomed ultra surfaces. Verified CSS fade and muted inline autoplay separately with temporary media outside the checkout. The fast suite failed because an unpinned ChessFly checkout returned bc81557 while the demo provenance test requires c33db9f. Pin that job to the same source revision as the nightly suite and fetch-data. No reference files or test expectations changed.
