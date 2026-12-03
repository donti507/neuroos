# Scientific Visualization Standards (Phase 5A)

1. **Mandatory Provenance & Epistemic Badges:** Every chart, 3D viewport HUD, and table header must display:
   - `Dataset` + `Release` (e.g., `FAFB v783`), `Coordinate Space` + `Units` (`FAFB14 µm`), and `EpistemicStatus` (`ESTABLISHED_V2`, `V3_AUDIT`, `IN_SILICO_CAUSAL`, `EXPLORATORY`).
2. **Anatomical Orientation & Scale:**
   - Every 3D viewport renders a live **XYZ orientation triad** (`A/P`, `D/V`, `L/R` when anatomical axes are registered; explicitly labelled `Model Topology Axes` in 2D/3D topology mode).
   - Every 3D and orthographic `XY/XZ/YZ` view renders a **calibrated scale bar** in `µm` (`10 µm`, `50 µm`, `100 µm` auto-stepped).
3. **Colorblind-Safe Palettes & Contrast:**
   - Cell families use **Okabe-Ito** (`#0072B2`, `#D55E00`, `#E69F00`, `#009E73`, `#CC79A7`, `#56B4E9`) with WCAG AA `>= 4.5:1` text contrast in both dark (`#0D1117`) and light (`#F6F8FA`) themes.
   - Continuous scales use `Viridis` (non-negative sensitivity/amplitude) or `RdBu_r` (signed drift/log-gain) with explicit numeric colorbars and units.
4. **Honest Missing-Data & Uncertainty Representation:**
   - Missing neuron angles (`null`/`NaN`) render as `◇` fallback markers (never interpolated onto the ring).
   - Invalid slow-subspace headings (`H-3`) render as gaps/`NaN` (never bridged silently).
   - Unstable Jacobians (`|lambda_1| > 1.0`) trigger an explicit red instability flag (`#F85149`).
   - Schematic diagrams (`PB/FB/EB` atlas, 6-node feedback graph) carry an explicit `"Non-registered schematic — not physical brain coordinates"` caption.
5. **Banned Visual Patterns:** Zero decorative gradients, zero glowing particle backgrounds, zero 3D perspective pie/donut charts, and zero unlabelled axes.
