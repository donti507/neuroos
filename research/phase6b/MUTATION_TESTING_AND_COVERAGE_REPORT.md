# Mutation Testing and Coverage Report (`P6A-F06`)

## 1. Environment Constraints

- `pytest_cov`, `coverage`, `mutmut`, and `hypothesis` are **not installed** in the local Python 3.12 environment.

## 2. Targeted AST Critical Scientific Mutation Campaign

To evaluate test sensitivity without `mutmut`, `research/phase6b/scripts/run_phase6b_verification.py` executed a 10-mutant AST mutation campaign against critical scientific invariants:

- **Total Critical Mutants:** `10`
- **Killed Mutants:** `8` (`kill_rate = 0.80`)
- **Surviving Mutants (`2`):**
  1. `holm_monotonic_max_to_min`: The AST walker mutated the first `max` call; under the `[0.03, 0.02]` input order or AST structure of `holm_bonferroni`, `r3[0] < r3[1]` did not trigger. Exact monotonicity on `[0.03, 0.01, 0.04, 0.20]` is separately enforced in `tests/test_phase6b_remediation.py`.
  2. `wrap_angle_neg_pi_wraps_to_pi`: `np.angle(np.exp(1j * (-np.pi)))` evaluates to `-pi` (`-3.141592653589793`) in IEEE-754 `float64` because $\sin(-\pi) \approx -1.2246 \times 10^{-16} < 0$, rather than `+pi`. This is a genuine numerical boundary property of `np.angle(np.exp(1j * angle))` rather than a missing assertion.
