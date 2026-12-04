# NeuroOS Phase 5G — Neural Dynamics Validation

Implemented in `src/neuroos/biophys/dynamics.py` (`POST /api/v1/biophys/dynamics`):
- **Fixed-Point & Local Jacobian Stability:** Uses `scipy.optimize.root` on `tanh(W_sub^T x + 0.1) - x = 0` and computes the full eigenvalue spectrum of `J = diag(sech^2) W_sub^T - I`, reporting raw `jacobian_max_real_eig` and `locally_stable` without concealing unstable modes via averaging.
- **E/I Balance & Structural-Functional Correlation:** Computes `exc_sum / inh_sum` and upper-triangular Pearson `r` between `|W|` and simulated membrane-potential functional connectivity.
- **PCA & Resilience:** SVD-based PCA (`explained_variance_ratio` + 2D trajectory) and progressive lesion resilience curve (`0%`, `10%`, `25%`, `50%` edge removal). *(Optional UMAP is not installed in the base environment; PCA is used directly.)*
