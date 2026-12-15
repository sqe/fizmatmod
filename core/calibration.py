"""Automated system identification & parameter calibration.

Given historical event logs (synthetic telemetry), infer the coupling constants
and stiffness weights of the Hamiltonian model by minimizing the mismatch
between a simulated trajectory and observed coordinates. Two optimizers are
provided:

* ``least_squares`` -- scipy.optimize.least_squares (gradient-based, robust)
* ``nelder_mead``   -- scipy.optimize.minimize(method='Nelder-Mead') (gradient-free)

Both operate on the same objective: sum of squared weighted residuals between
simulated and observed coordinates at each observation time. Weighting is done
per-observation via ``sigma`` (a scalar or a per-observation array), which is
what makes the engine noise-robust (M4.1): observations with larger uncertainty
are down-weighted in the objective. A 2D ``sigma`` of shape (n_observations,
n_coords) additionally down-weights coordinates with larger scale.
"""
from __future__ import annotations

import numpy as np

try:
    from scipy.optimize import least_squares, minimize
except ImportError as exc:  # pragma: no cover - scipy is a hard dependency
    raise ImportError("scipy is required for calibration: pip install scipy") from exc

from .integrators import integrate
from .model import HamiltonianSystem

# Penalty returned for parameter values that make the stiffness matrix non-PSD.
_INFEASIBLE_PENALTY = 1e6


def _parse_unknowns(system, unknowns):
    """Return (names, initial values) for the requested unknowns."""
    names = []
    values = []
    for u in unknowns:
        if u.startswith("stiffness_diag[") and u.endswith("]"):
            i = int(u[len("stiffness_diag["):-1])
            if not (0 <= i < system.n):
                raise ValueError(f"stiffness_diag index {i} out of range for n={system.n}")
            names.append(f"stiffness_diag[{i}]")
            values.append(float(system.stiffness_diag[i]))
        elif u.startswith("couplings[") and u.endswith("]"):
            key = u[len("couplings["):-1]  # e.g. "0-1"
            i, j = key.split("-")
            if not (0 <= int(i) < system.n and 0 <= int(j) < system.n and i != j):
                raise ValueError(f"invalid coupling index pair ({i}, {j}) for n={system.n}")
            names.append(f"couplings[{i}-{j}]")
            values.append(float(system.couplings.get((int(i), int(j)), 0.0)))
        else:
            raise ValueError(f"unknown parameter {u!r}; use stiffness_diag[i] or couplings[i-j]")
    return names, values


def _build_system(base, names, values):
    """Build a new HamiltonianSystem with the given parameter values substituted.

    Raises ValueError if the resulting stiffness matrix is not positive semidefinite.
    """
    masses = base.masses.copy()
    stiffness = base.stiffness_diag.copy()
    couplings = dict(base.couplings)
    for name, val in zip(names, values):
        if name.startswith("stiffness_diag["):
            i = int(name[len("stiffness_diag["):-1])
            stiffness[i] = val
        elif name.startswith("couplings["):
            key = name[len("couplings["):-1]
            i, j = key.split("-")
            couplings[(int(i), int(j))] = val
    return HamiltonianSystem(masses=masses, stiffness_diag=stiffness, couplings=couplings)


def _simulate_to(system, q0, p0, t_obs, dt=None):
    """Integrate from (q0, p0) to each observation time; return array of q at t_obs."""
    t_obs = np.asarray(t_obs, dtype=float)
    if len(t_obs) == 0:
        return np.zeros((0, system.n))
    t_max = float(t_obs[-1])
    if dt is None:
        dt = max(0.01, t_max / 200.0) if t_max > 0 else 0.01
    t, Q, P = integrate(system, q0, p0, (0.0, t_max), dt, method="ruth_forest")
    # Interpolate each observation time onto the trajectory.
    out = np.zeros((len(t_obs), system.n))
    for k, tk in enumerate(t_obs):
        out[k] = np.array([np.interp(tk, t, Q[:, i]) for i in range(system.n)])
    return out


def _normalize_sigma(sigma, n_obs, n_coords=None):
    """Return a per-observation sigma array with shape (n_obs, 1) or (n_obs, n_coords).

    Accepts a scalar (broadcast to all observations and coordinates), an array of
    shape ``(n_obs,)`` (per-observation weighting, broadcast over coordinates), or
    an array of shape ``(n_obs, n_coords)`` (per-observation *and* per-coordinate
    weighting, e.g. heteroscedastic noise with different scales per coordinate).
    """
    if sigma is None:
        return np.ones((n_obs, 1), dtype=float)
    sig = np.asarray(sigma, dtype=float)
    if sig.ndim == 0:
        return np.full((n_obs, 1), float(sig))
    if sig.shape == (n_obs,):
        return np.repeat(sig[:, None], n_coords if n_coords is not None else 1, axis=1)
    if sig.ndim == 2 and (n_coords is None or sig.shape[1] == n_coords):
        if np.any(sig <= 0):
            raise ValueError("sigma must be strictly positive")
        return sig
    raise ValueError(f"sigma must be a scalar, shape ({n_obs},) or ({n_obs}, {n_coords}); got {sig.shape}")


def _make_residuals(system, names, q0, p0, t_obs, q_obs, sigma, dt=None):
    """Build a weighted-residual function for the given unknowns.

    Returns residuals r_i = (q_sim(t_i) - q_obs(t_i)) / sigma_i, flattened.
    Parameter values that make the stiffness matrix non-PSD return a large
    penalty vector instead of raising, so the optimizer can move away from
    infeasible regions rather than crash.
    """
    sig = _normalize_sigma(sigma, len(t_obs), system.n)

    def residuals(x):
        try:
            sys = _build_system(system, names, x)
        except ValueError:
            return np.full(len(t_obs) * system.n, _INFEASIBLE_PENALTY)
        q_sim = _simulate_to(sys, q0, p0, t_obs, dt=dt)
        r = (q_sim - q_obs) / sig
        return r.ravel()

    return residuals


def inject_noise(observations, sigma=0.05, seed=42):
    """Add deterministic Gaussian noise to observed coordinates.

    ``sigma`` is the relative standard deviation: each coordinate's noise scale
    is ``sigma * max(|q_i|, floor)`` with a small floor so near-zero coordinates
    still get meaningful noise. The same seed always produces the same noisy set,
    which keeps tests reproducible (M4.1).
    """
    rng = np.random.default_rng(seed)
    out = []
    for o in observations:
        q = np.asarray(o["q"], dtype=float)
        scale = sigma * np.maximum(np.abs(q), 1e-3)
        q_noisy = q + rng.normal(0.0, scale)
        out.append({"t": float(o["t"]), "q": q_noisy.tolist()})
    return out


def calibrate(system, observations, q0, p0, unknowns=None, method="least_squares", dt=None, sigma=None):
    """Fit unknown parameters to observed coordinates.

    Parameters
    ----------
    system : HamiltonianSystem
        Base model (initial parameter values).
    observations : list of dicts with keys ``t`` and ``q`` (observed coordinates).
    q0, p0 : array-like
        Initial state used to simulate forward.
    unknowns : list of str, optional
        Parameter names to fit (default: all stiffness_diag + couplings).
    method : 'least_squares' or 'nelder_mead'
        Optimizer to use.
    dt : float, optional
        Integration step for the forward simulation (default: adaptive, ~t_max/200).
    sigma : float or list of float, optional
        Per-observation noise scale for weighted least squares (M4.1). A scalar
        is broadcast to all observations; a list must have one entry per
        observation. A 2D array of shape ``(n_observations, n_coords)`` gives
        per-observation *and* per-coordinate weighting (heteroscedastic noise
        with different scales per coordinate). Defaults to 1.0 (unweighted).

    Returns
    -------
    dict with keys: params, residuals, cost, method, success, n_observations
    """
    if unknowns is None:
        unknowns = [f"stiffness_diag[{i}]" for i in range(system.n)] + [f"couplings[{i}-{j}]" for (i, j) in system.couplings]
    names, initial_values = _parse_unknowns(system, unknowns)
    if len(names) == 0:
        raise ValueError("no unknowns requested")

    t_obs = np.array([float(o["t"]) for o in observations], dtype=float)
    q_obs = np.array([np.asarray(o["q"], dtype=float) for o in observations], dtype=float)
    if q_obs.shape != (len(t_obs), system.n):
        raise ValueError(f"expected q_obs of shape ({len(t_obs)}, {system.n})")
    q0 = np.asarray(q0, dtype=float)
    p0 = np.asarray(p0, dtype=float)

    residuals_fn = _make_residuals(system, names, q0, p0, t_obs, q_obs, sigma, dt=dt)
    x0 = np.array(initial_values, dtype=float)
    # Bounds: stiffness must stay positive; couplings can be any sign but keep >= -10.
    lower = np.array([1e-3 if name.startswith("stiffness_diag[") else -10.0 for name in names], dtype=float)
    upper = np.array([1000.0 if name.startswith("stiffness_diag[") else 10.0 for name in names], dtype=float)

    if method == "least_squares":
        res = least_squares(residuals_fn, x0, bounds=(lower, upper), method="trf", max_nfev=200)
        # status 1 = gtol, 2 = ftol, 3 = xtol, 4 = both ftol+xtol: all successful.
        # status 0 = max nfev exceeded (not converged); -1/-2 = errors.
        success = bool(res.status in (1, 2, 3, 4) or res.optimality < 0.5)
        cost = float(np.sum(res.fun ** 2))
        x_opt = res.x
    elif method == "nelder_mead":
        def obj(x):
            return float(np.sum(residuals_fn(x) ** 2))
        res = minimize(obj, x0, method="Nelder-Mead", options={"maxiter": 500, "xatol": 1e-6, "fatol": 1e-8})
        success = bool(res.success)
        cost = float(obj(res.x))
        x_opt = res.x
    else:
        raise ValueError(f"unknown method {method!r}; use 'least_squares' or 'nelder_mead'")

    params = dict(zip(names, x_opt.tolist()))
    final_sys = _build_system(system, names, x_opt) if np.all(np.isfinite(x_opt)) else None
    if final_sys is not None:
        q_sim = _simulate_to(final_sys, q0, p0, t_obs, dt=dt)
        sig = _normalize_sigma(sigma, len(t_obs), system.n)
        residuals = ((q_sim - q_obs) / sig).ravel().tolist()
    else:
        residuals = [float("nan")] * (len(t_obs) * system.n)
    return {
        "params": params,
        "residuals": residuals,
        "cost": cost,
        "method": method,
        "success": success,
        "n_observations": len(t_obs),
        "system": final_sys.to_dict() if final_sys is not None else None,
    }


def identifiability(system, observations, q0, p0, unknowns=None, method="least_squares", sigma=None):
    """Estimate per-parameter standard errors and 95% confidence intervals.

    Fits the parameters (via :func:`calibrate`), then computes the Jacobian of
    the weighted residuals at the optimum and inverts the Fisher information
    matrix ``F = J^T J``. The per-parameter standard error is the square root of
    the diagonal of ``F^{-1}``; the 95% interval is ``x_hat +/- 1.96 * se``.
    This is the standard weighted-least-squares / Cramér–Rao estimate and it
    shrinks as more observations are added (M4.2).

    Returns a dict with keys: params, standard_errors, confidence_intervals_95,
    cost, success, identifiable, n_observations. If the Fisher information is
    singular (e.g. too few observations), standard errors are reported as ``inf``
    and the result is flagged with ``identifiable=False``.

    Parameters
    ----------
    system : HamiltonianSystem
        Base model (initial parameter values).
    observations : list of dicts with keys ``t`` and ``q`` (observed coordinates).
    q0, p0 : array-like
        Initial state used to simulate forward.
    unknowns : list of str, optional
        Parameter names to fit (default: all stiffness_diag + couplings).
    method : 'least_squares' or 'nelder_mead'
        Optimizer to use for the initial fit.
    sigma : float or array, optional
        Per-observation (or per-coordinate) noise scale; see :func:`calibrate`.
    """
    result = calibrate(system, observations, q0, p0, unknowns=unknowns, method=method, sigma=sigma)
    names = list(result["params"].keys())
    x_opt = np.array(list(result["params"].values()), dtype=float)
    t_obs = np.array([float(o["t"]) for o in observations], dtype=float)
    q_obs = np.array([np.asarray(o["q"], dtype=float) for o in observations], dtype=float)
    residuals_fn = _make_residuals(system, names, q0, p0, t_obs, q_obs, sigma)

    # Jacobian of weighted residuals at the optimum (central finite differences).
    n_resid = len(residuals_fn(x_opt))
    J = np.zeros((n_resid, len(names)))
    for j in range(len(names)):
        dx = 1e-6 * max(abs(x_opt[j]), 1.0)
        x_plus = x_opt.copy()
        x_plus[j] += dx
        x_minus = x_opt.copy()
        x_minus[j] -= dx
        J[:, j] = (residuals_fn(x_plus) - residuals_fn(x_minus)) / (2.0 * dx)

    F = J.T @ J
    try:
        cov = np.linalg.inv(F)
        identifiable = True
    except np.linalg.LinAlgError:
        cov = np.linalg.pinv(F)
        identifiable = False
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    if not np.all(np.isfinite(se)):
        identifiable = False
        se = np.full(len(names), np.inf)

    ci = {}
    for name, x, s in zip(names, x_opt, se):
        if np.isfinite(s):
            ci[name] = [float(x - 1.96 * s), float(x + 1.96 * s)]
        else:
            ci[name] = [float("nan"), float("nan")]
    return {
        "params": result["params"],
        "standard_errors": dict(zip(names, se.tolist())),
        "confidence_intervals_95": ci,
        "cost": result["cost"],
        "success": result["success"],
        "identifiable": identifiable,
        "n_observations": len(t_obs),
    }
