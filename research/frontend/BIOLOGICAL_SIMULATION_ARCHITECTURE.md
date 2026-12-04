# NeuroOS Phase 5G — Biological Simulation Architecture

## 1. Core Modules (`src/neuroos/biophys/`)
- `models.py`: Standardized `SimulationConfig`, `StimulusSpec`, `NeuronModelType`, `SolverType`, `SynapseMode`, `CapabilityLevel`, and pre-execution `estimate_simulation_resources()`.
- `engine.py`: Dual-backend `run_biological_simulation()` supporting CPU NumPy/SciPy CSR reference and PyTorch CUDA (`torch.sparse_coo_tensor`) acceleration with automatic device detection (`resolve_biophys_device`), configurable `float32`/`float64` precision, delay ring-buffer (`delay_ms`), selective neuron recording, chunked cancellation, and JSON checkpointing.

## 2. Capability Levels (`CapabilityLevel`)
Every simulation explicitly tags its output with one of:
`anatomically_indexed` < `connectivity_available` < `computationally_simulatable` < `exploratory_biological_model` < `experimentally_calibrated` < `independently_validated`.
Generic biophysical models on FlyWire connectomes are strictly tagged `exploratory_biological_model` and never promoted to `experimentally_calibrated`.
