# Calibration: telemetry mapping, noise-robust fitting & identifiability

This document describes how the committed synthetic telemetry is mapped onto the
Hamiltonian model, how the weighted least-squares engine fits it (M4.1), and how
per-parameter confidence intervals are estimated (M4.2). All steps run fully offline
against the committed `data/synthetic/*.csv` dataset — no network, no credentials.

## Telemetry-to-model mapping (M3.3)

The committed dataset has no resource-price or downtime columns, so the pipeline fits a
**reduced 3-coordinate model** (`core/telemetry.py`) rather than the full 5-variable
platform model:

| Telemetry column | Model coordinate | Notes |
|------------------|-------------------|-------|
| `features_delivered` | `q_1` (cumulative deployments-like count) | cumsum over the 12 months |
| `toil_hours`        | `q_2` (cumulative toil hours)           | cumsum over the 12 months |
| `incidents`         | `q_3` (cumulative incidents)              | cumsum over the 12 months |

The reduced system uses the default masses (`[1, 1, 1]`) and stiffness weights
(`diag [1, 2, 4]`) for those three coordinates and the default couplings among them
(`0.5` on `(0,1)`, `0.75` on `(0,2)`); the stiffness weights and couplings are then
fitted by `core.calibration.calibrate` (default: all stiffness_diag + couplings).

**Initial state.** `q0` is the first month's cumulative coordinate; `p0 = m * (q_1 - q_0) / Δt`
with `Δt = 1 month` (one time step per month). Observations are the cumulative coordinates
at each of the 12 months (`t = 0..11`).

**Weighting.** Each coordinate is scaled by its own magnitude (`max |q_obs[:, j]|`) and
used as a per-coordinate sigma (M4.1 heteroscedastic weighting), so the objective reflects
relative error rather than absolute scale. Residuals are therefore O(1), not in raw units.

**Usage:**

```python
from core.telemetry import fit_from_telemetry
result = fit_from_telemetry(team="platform")   # or any team in TEAMS
# result: {team, params, cost, residuals, success, n_observations, system}
```

**Acceptance criteria (M3.3):** given the committed synthetic telemetry, the pipeline
produces a fitted parameter set with finite cost and bounded residuals (max |weighted
residual| < 5.0, mean ≈ 0.2–0.5) for every team; see `tests/test_telemetry.py`.

## Noise-robust calibration (M4.1)

`core.calibration.calibrate(..., sigma=...)` minimizes the sum of squared **weighted**
residuals `r_i = (q_sim(t_i) - q_obs(t_i)) / sigma_i`. `sigma` may be:

- a scalar (broadcast to all observations and coordinates),
- an array of shape `(n_observations,)` (per-observation weighting), or
- an array of shape `(n_observations, n_coords)` (per-observation *and* per-coordinate
  weighting — used by the telemetry pipeline).

`core.calibration.inject_noise(observations, sigma=0.05, seed=42)` adds deterministic
Gaussian noise (relative standard deviation `sigma` per coordinate, with a small floor)
to synthetic observations; the same seed always produces the same noisy set.

**Acceptance criteria (M4.1):** with 5% Gaussian noise on observations, the fitted coupling
is within 0.1 of truth (`tests/test_calibration.py::test_calibration_noise_robust_within_tolerance`);
the **mean** squared weighted residual per observation decreases as more observations are
added (`test_calibration_cost_decreases_per_observation`). Note the total cost grows with
more observations because it sums over more terms — the per-observation mean is the
meaningful metric. See `tests/test_calibration.py`.

## Identifiability & confidence intervals (M4.2)

`core.calibration.identifiability(system, observations, q0, p0, unknowns=None, method=..., sigma=...)`
fits the parameters (via `calibrate`), then computes the Jacobian of the weighted residuals
at the optimum and inverts the Fisher information matrix `F = JᵀJ`. The per-parameter
standard error is the square root of the diagonal of `F⁻¹`; the 95% interval is
`x_hat ± 1.96 * se`. This is the standard weighted-least-squares / Cramér–Rao estimate and
it shrinks as more observations are added.

If the Fisher information is singular (e.g. too few observations), standard errors are
reported as `inf` and the result is flagged with `identifiable=False`.

**Acceptance criteria (M4.2):** confidence intervals are finite and shrink as observations
increase (`tests/test_calibration.py::test_identifiability_intervals_shrink_with_observations`);
see `tests/test_calibration.py`.
