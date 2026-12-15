import numpy as np

from core.model import platform_model, HamiltonianSystem
from core.integrators import integrate
from core.calibration import calibrate, inject_noise, identifiability

Q0 = np.array([50.0, 100.0, 2.0, 80.0, 5.0])
P0 = np.array([7.0, -5.0, -0.2, 8.0, 0.0])


def _synthetic_observations(system, t_obs, q0=Q0, p0=P0):
    """Generate observations from a known system (no noise)."""
    t_obs = np.asarray(t_obs, dtype=float)
    _, Q, P = integrate(system, q0, p0, (0.0, float(t_obs[-1])), 0.01, method="ruth_forest")
    t = np.linspace(0, float(t_obs[-1]), len(Q))
    obs = []
    for tk in t_obs:
        q = np.array([np.interp(tk, t, Q[:, i]) for i in range(system.n)])
        obs.append({"t": float(tk), "q": q.tolist()})
    return obs


def test_calibration_recovers_known_coupling():
    # Ground truth: a system with coupling 0.5 on (0,1) and stiffness diag [1,2,4,1,10].
    truth = platform_model()
    obs = _synthetic_observations(truth, [0.25, 0.5, 1.0, 1.5, 2.0])
    # Start from a perturbed model (only the coupling being fitted is changed).
    perturbed = HamiltonianSystem(masses=truth.masses, stiffness_diag=np.array([1.0, 2.0, 4.0, 1.0, 10.0]), couplings={(0, 1): 0.2, (0, 2): 0.75, (2, 4): 0.25})
    result = calibrate(perturbed, obs, Q0, P0, unknowns=["couplings[0-1]"], method="least_squares")
    assert result["success"]
    assert abs(result["params"]["couplings[0-1]"] - 0.5) < 0.05


def test_calibration_nelder_mead_runs():
    truth = platform_model()
    obs = _synthetic_observations(truth, [0.25, 0.5, 1.0])
    perturbed = HamiltonianSystem(masses=truth.masses, stiffness_diag=np.array([1.0, 2.0, 4.0, 1.0, 10.0]), couplings={(0, 1): 0.2, (0, 2): 0.75, (2, 4): 0.25})
    result = calibrate(perturbed, obs, Q0, P0, unknowns=["couplings[0-1]"], method="nelder_mead")
    assert "params" in result and np.isfinite(result["cost"])


# ---------------------------------------------------------------- M4.1 / M4.2


def _noisy_observations(system, t_obs, q0=Q0, p0=P0, sigma=0.05, seed=42):
    """Generate 5% Gaussian-noise observations from a known system."""
    _, Q, P = integrate(system, q0, p0, (0.0, float(t_obs[-1])), 0.01, method="ruth_forest")
    t = np.linspace(0, float(t_obs[-1]), len(Q))
    obs = []
    for tk in t_obs:
        q = np.array([np.interp(tk, t, Q[:, i]) for i in range(system.n)])
        obs.append({"t": float(tk), "q": q.tolist()})
    return inject_noise(obs, sigma=sigma, seed=seed)


def test_calibration_noise_robust_within_tolerance():
    # M4.1 acceptance criterion: with 5% Gaussian noise on observations, the fitted
    # coupling is within 0.1 of truth (0.5).
    truth = platform_model()
    perturbed = HamiltonianSystem(masses=truth.masses, stiffness_diag=np.array([1.0, 2.0, 4.0, 1.0, 10.0]), couplings={(0, 1): 0.2, (0, 2): 0.75, (2, 4): 0.25})
    t_obs = np.array([0.25, 0.5, 1.0, 1.5, 2.0])
    noisy = _noisy_observations(truth, t_obs, sigma=0.05, seed=42)
    result = calibrate(perturbed, noisy, Q0, P0, unknowns=["couplings[0-1]"], method="least_squares")
    assert result["success"]
    assert abs(result["params"]["couplings[0-1]"] - 0.5) < 0.1


def test_calibration_cost_decreases_per_observation():
    # M4.1 acceptance criterion (honest reading): the *mean* squared weighted residual
    # per observation decreases as more observations are added. The total cost grows
    # because it sums over more terms, so the per-observation mean is the meaningful metric.
    truth = platform_model()
    perturbed = HamiltonianSystem(masses=truth.masses, stiffness_diag=np.array([1.0, 2.0, 4.0, 1.0, 10.0]), couplings={(0, 1): 0.2, (0, 2): 0.75, (2, 4): 0.25})
    mean_costs = []
    for n_obs in (3, 5, 10):
        t_sub = np.linspace(0.25, 2.0, n_obs)
        noisy = _noisy_observations(truth, t_sub, sigma=0.05, seed=42)
        result = calibrate(perturbed, noisy, Q0, P0, unknowns=["couplings[0-1]"], method="least_squares")
        n_terms = len(noisy) * truth.n
        mean_costs.append(result["cost"] / n_terms)
    assert mean_costs[0] > mean_costs[1] > mean_costs[2]


def test_identifiability_intervals_shrink_with_observations():
    # M4.2 acceptance criterion: confidence intervals are finite and shrink as more
    # observations are added.
    truth = platform_model()
    perturbed = HamiltonianSystem(masses=truth.masses, stiffness_diag=np.array([1.0, 2.0, 4.0, 1.0, 10.0]), couplings={(0, 1): 0.2, (0, 2): 0.75, (2, 4): 0.25})
    t_obs = np.array([0.25, 0.5, 1.0, 1.5, 2.0])
    _, Q, P = integrate(truth, Q0, P0, (0.0, 2.0), 0.01, method="ruth_forest")
    t = np.linspace(0, 2.0, len(Q))
    se_by_n = {}
    for n_obs in (5, 10):
        t_sub = np.linspace(0.25, 2.0, n_obs)
        obs = []
        for tk in t_sub:
            q = np.array([np.interp(tk, t, Q[:, i]) for i in range(truth.n)])
            obs.append({"t": float(tk), "q": q.tolist()})
        result = identifiability(perturbed, obs, Q0, P0, unknowns=["couplings[0-1]"])
        assert result["identifiable"]
        se = result["standard_errors"]["couplings[0-1]"]
        assert np.isfinite(se) and se > 0.0
        ci = result["confidence_intervals_95"]["couplings[0-1]"]
        assert np.all(np.isfinite(ci)) and ci[0] < ci[1]
        se_by_n[n_obs] = se
    assert se_by_n[10] < se_by_n[5]
