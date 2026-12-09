# NeuroOS presentation and theme

Acceptance criteria

- Use a compact, readable type hierarchy and report grid at desktop and mobile widths.
- Apply light and dark mode to the page, scientific plots, and existing 3D views together.
- Provide a toggleable spatial grid and verify that changing theme preserves the live scene.

Changes and verification

- Refined the shared type scale, spacing, documentation width, and report figures and outcome rows.
- Added a persistent theme control with the system preference as the default. Applied theme tokens to canvas plots, the anatomy background and lighting, and the optional floor grid.
- Compiled Tailwind CSS and ran `node --test site/tests/*.test.mjs`. All seven tests passed.
- Chromium checks passed at 1440 and 390 CSS pixels in both themes. Verified report and documentation proportions, saved preference across pages, canvas and WebGL repainting, no horizontal overflow on the checked pages, and preservation of the live 3D canvas, timeline, and grid state when switching themes.
