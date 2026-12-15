import numpy as np
import pytest

from core.model import HamiltonianSystem, platform_model
from core.integrators import integrate, velocity_verlet, ruth_forest
from core.energy import hamiltonian_drift, action_integral, max_abs_drift

Q0 = np.array([50.0, 100.0, 2.0, 80.0, 5.0])
P0 = np.array([7.0, -5.0, -0.2, 8.0, 0.0])
H0 = 17229.52  # from the original paper's positive-outcome example


def test_hamiltonian_matches_paper():
    sys = platform_model()
    assert abs(sys.hamiltonian(Q0, P0) - H0) < 1e-6


def test_hamiltonian_gradient_matches_finite_difference():
    sys = platform_model()
    q, p = Q0.copy(), P0.copy()
    dHdq, dHdp = sys.hamiltonian_gradient(q, p)
    eps = 1e-6
    for i in range(sys.n):
        qp = q.copy(); qp[i] += eps
        assert abs(dHdq[i] - (sys.hamiltonian(qp, p) - sys.hamiltonian(q, p)) / eps) < 1e-4
        pp = p.copy(); pp[i] += eps
        assert abs(dHdp[i] - (sys.hamiltonian(q, pp) - sys.hamiltonian(q, p)) / eps) < 1e-4


def test_velocity_verlet_conserves_energy():
    sys = platform_model()
    t, Q, P = integrate(sys, Q0, P0, (0.0, 5.0), 0.05, method="velocity_verlet")
    H = hamiltonian_drift(sys, t, Q, P)
    assert max_abs_drift(H) / H0 < 1e-2


def test_ruth_forest_conserves_energy_better():
    sys = platform_model()
    t, Q, P = integrate(sys, Q0, P0, (0.0, 5.0), 0.05, method="ruth_forest")
    H = hamiltonian_drift(sys, t, Q, P)
    assert max_abs_drift(H) / H0 < 1e-4


def test_ruth_forest_is_more_accurate_than_verlet():
    sys = platform_model()
    t, Q1, P1 = integrate(sys, Q0, P0, (0.0, 5.0), 0.05, method="velocity_verlet")
    t2, Q2, P2 = integrate(sys, Q0, P0, (0.0, 5.0), 0.05, method="ruth_forest")
    # Compare against a fine-grained reference solution.
    t3, Qref, _ = integrate(sys, Q0, P0, (0.0, 5.0), 0.001, method="ruth_forest")
    err1 = np.max(np.abs(Q1[-1] - Qref[-1]))
    err2 = np.max(np.abs(Q2[-1] - Qref[-1]))
    assert err2 < err1


def test_action_integral_is_finite():
    sys = platform_model()
    t, Q, P = integrate(sys, Q0, P0, (0.0, 1.0), 0.05, method="ruth_forest")
    S = action_integral(sys, t, Q, P)
    assert np.isfinite(S)
