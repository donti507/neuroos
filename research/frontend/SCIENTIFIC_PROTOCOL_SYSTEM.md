# Scientific Protocol System (Phase 5K Track E)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`protocols.py`](file:///e:/NeuroOS/src/neuroos/lab/protocols.py) (`ProtocolRegistry`, `BUILTIN_PROTOCOL_TEMPLATES`)

## Capabilities

- **10 Built-In Templates:** `electrophysiology`, `compass_circuit`, `synaptic_plasticity`, `neural_ablation`, `cross_reconstruction`, `parameter_uncertainty`, `model_calibration`, `circuit_discovery`, `computational_scalability`, and `comparative_connectomics`.
- **Immutable Versioning:** `create_protocol` increments `(protocol_id, version)` without mutating prior versions; `approve_protocol` records `approver` and `status='approved'`.
