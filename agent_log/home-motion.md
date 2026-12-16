# Home viewer motion

Goal and acceptance criteria before implementation

Keep the home camera orbiting automatically while visible. Resume after user interaction, scrolling back, or returning to the tab. Respect reduced motion by default and allow manual play and pause. Keep Explore manual.

Changes in site/js/scene3d.mjs and site/styles/ultra.css

- Separate automatic playback from temporary OrbitControls gestures. Resume on end and on visibility changes. Increase home orbit speed to 0.75 (one turn per 80 seconds at normal frame rates).
- Provide Play rotation and Pause rotation alongside Fullscreen, including in the Surface toolbar. Default to paused if the browser requests reduced motion.
- Add scripts/check_home_motion.py to observe real OrbitControls azimuth in desktop and mobile Chromium, including manual playback, interaction and scroll recovery.

Verification

- node --test site/tests/*.test.mjs passed all 25 tests.
- npm run build in frontend passed.
- Run python scripts/check_home_motion.py against the generated site served on port 8765 for browser regression coverage.
