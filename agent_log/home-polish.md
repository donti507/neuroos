# Home hero and rotation

Acceptance criteria before implementation

Start on the front view with Blender family colors and a cover poster fading over 800 ms after the first draw. Pause during contact, resume after two idle seconds and ramp for one second. Honor explicit pause and reduced motion. Check real mouse and touch drags and capture both viewports at 0.5 s, 3 s and three seconds after release. Run build and tests and open an unmerged PR.

## Implementation

- Shared the rotation policy and Blender palette in `site/js/home-view.mjs`. Pointer release, cancellation, lost capture, touch end and wheel activity reset the idle deadline. The enabled state survives the preview handoff. The full camera clock is independent of queued WebGL work.
- Updated `site/tools/pack-anatomy.mjs`, `preview.bin.gz`, `site/js/preview.mjs`, `scene3d.mjs` and `workbench.mjs` to show branches and somata from all six families, use a shared front projection fitted to the poster landmarks, and wait for contact to end before swapping canvases. No changes to the full skeletons or simulation data.
- Matched the home frame to the 16:9 poster in `site/styles/ultra.css`. The opacity transition lasts 800 ms except with reduced motion.
- Added tests in `site/tests/home-view.test.mjs`, `scripts/check_home_polish.py` and `scripts/check_home_motion.py` and screenshot uploads in the site CI job.

## Local checks

`npm run build` in frontend passed with Vite's existing chunk-size advisory. `node --test site/tests/*.test.mjs` passed 32 tests. Playwright captured both screen sizes and checked preview drags and explicit pause. A full camera regression initially failed under software rendering. Separating the camera clock from frame submission restored motion at the three-second sample. CI repeats both browser scripts. For the full camera test, the existing harness isolates one real neuron after loading to bound SwiftShader cost.
