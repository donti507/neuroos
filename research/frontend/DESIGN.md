# NeuroOS Laboratory Design System (`DESIGN.md`)

## 1. Visual Atmosphere & Design Philosophy
NeuroOS is a **cockpit-dense (`Density 8/10`), high-precision computational neuroscience and connectomics research workbench** inspired by Neuroglancer, CATMAID, neuPrint, and FlyWire Codex.
- **Viewport Dominance:** >=70% of the 1440x900+ desktop canvas is dedicated to the 3D WebGL2/Three.js anatomical viewport and synchronized scientific plots.
- **Strict Anti-Patterns (Banned):** Zero decorative gradients, zero glowing neural particles, zero oversized marketing hero headings, zero excessive rounded cards (`4px` technical radius), zero pure `#000000`, zero AI purple/neon accents, and zero fabricated metrics.
- **Epistemic Transparency:** Every displayed number, plot, and panel explicitly surfaces its source dataset, physical units (`um`, `deg`, `ms`, `rad^2/s`), uncertainty, and `EpistemicStatus` badge (`ESTABLISHED_V2`, `V3_AUDIT`, `IN_SILICO_CAUSAL`, `EXPLORATORY`).

## 2. Color Calibration (Neutral Slate/Zinc + Singular Cobalt Accent)
### Dark Laboratory Mode (Default for 3D WebGL & Microscopy)
- **Void Canvas (`#0D1117`):** Primary viewport and deep workspace background (off-black slate, never `#000000`).
- **Instrument Surface (`#161B22`):** Dockable sidebars, plot containers, and inspector panels.
- **Elevated Control (`#1F2630`):** Active tabs, table headers, and interactive toolbars.
- **Hairline Border (`#30363D`):** 1px structural dividers separating panels without drop shadows.
- **Primary Text (`#E6EDF3`) & Muted Label (`#8B949E`):** High-contrast neutral typography (`>= 4.5:1` WCAG AA).
- **Primary Accent — Clinical Cobalt (`#2F81F7`):** Active selection, focus rings, and primary run triggers (saturation < 80%).
- **Semantic Status Tokens:** Parity Pass (`#3FB950`), Exploratory / Audit Caution (`#D29922`), Parity Fail / Instability `|lambda_1| > 1.0` (`#F85149`).

### Light Publication Mode (High-Contrast Daylight & Print Export)
- **Paper Canvas (`#F6F8FA`), Surface (`#FFFFFF`), Elevated (`#EAEEF2`), Border (`#D0D7DE`), Ink (`#1F2328`), Muted (`#656D76`), Cobalt Accent (`#0969DA`).**

### Accessible Scientific Colormaps (Colorblind-Safe)
- **Cell Families (Okabe-Ito):** `EPG` `#0072B2`, `PEN_a` `#D55E00`, `PEN_b` `#E69F00`, `PEG` `#009E73`, `Delta7` `#CC79A7`, `ER` `#56B4E9`, `Other` `#7F7F7F`.
- **Continuous Scales:** `Viridis` (sensitivity / magnitude) and `RdBu_r` (signed drift / log-gain).

## 3. Typographic Architecture
- **UI & Panel Headers:** `Geist` (`13px` body, `12px` dense inspector/table rows, `14px–16px` section headers, `-0.01em` tracking).
- **Numerical Telemetry, Coordinates & IDs:** `JetBrains Mono` with `font-variant-numeric: tabular-nums` mandatory for all `bodyId`s, `(x, y, z) um` coordinates, eigenvalues, $p$-values, and angular errors.

## 4. Layout & Component Behaviors
- **Desktop-First Instrument Shell:** Fixed `40px` top instrument bar; collapsible/dockable `280px` left hierarchy/config panel; `>=70%` center anatomical viewport with XYZ orientation triad and calibrated scale bar; collapsible `320px` right Neuron Inspector & Provenance panel; collapsible `180px–220px` bottom analytical plot dock with full-screen expand.
- **Crisp Geometry:** `4px` radius on panels/inputs/buttons; `2px` radius on epistemic status pills; `1px` solid hairline borders.
