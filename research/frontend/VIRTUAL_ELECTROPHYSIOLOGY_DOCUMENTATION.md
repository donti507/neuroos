# NeuroOS Phase 5G — Virtual Electrophysiology Documentation

Implemented in `src/neuroos/biophys/electrophysiology.py` and surfaced in `BioLabWorkspace.tsx` + `/api/v1/biophys/*`:
- **Current-Clamp (`POST /api/v1/biophys/simulate`):** Constant, pulse-train, ramp, and sinusoidal current injection (`nA`), membrane voltage traces (`mV`), spike raster, firing rates (`Hz`).
- **Voltage-Clamp (`POST /api/v1/biophys/voltage-clamp`):** Ideal passive single-compartment step clamp (`v_hold_mv`, `v_step_mv`, `i_steady_na = 0.45 nA` at `-65 -> -20 mV`).
- **F-I Curve (`POST /api/v1/biophys/fi-curve`):** Automated current amplitude sweep (`[1.0, 2.0, 3.0] nA` -> `[0.0, 25.0, 62.5] Hz` on LIF).
- **Signal & Spike-Train Analysis:** ISI mean/CV, binned spike-train autocorrelation, population synchrony `chi = var(mean_V)/mean(var_V)`, Welch PSD (`scipy.signal.welch`), dominant oscillation frequency (`31.25 Hz` in live BioLab capture), and explicitly labelled **LFP proxy** (`mean V_m`, never claimed as biological LFP).
