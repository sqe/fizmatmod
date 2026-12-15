"""Conservation-law invariants and phase-space action for the dynamical model.

These are the quantities a reviewer should expect to be (nearly) constant along
a trajectory: the Hamiltonian ``H`` itself, and the phase-space action integral

    S_ph = int ( sum_i p_i qdot_i - H(q, p) ) dt

which is the action of the phase-space Lagrangian ``L_ph = sum p_i qdot_i - H``.
A symplectic integrator keeps both bounded; a non-symplectic one drifts.
"""
from __future__ import annotations

import numpy as np


def hamiltonian_drift(system, t, Q, P):
    """Return the Hamiltonian along a trajectory (should be ~constant)."""
    H = np.zeros(len(t))
    for i in range(len(t)):
        H[i] = system.hamiltonian(Q[i], P[i])
    return H


def action_integral(system, t, Q, P):
    """Return the phase-space action S_ph = int (p . qdot - H) dt.

    Uses the trapezoidal rule on the integrand evaluated at each time point.
    """
    t = np.asarray(t, dtype=float)
    Q = np.asarray(Q, dtype=float)
    P = np.asarray(P, dtype=float)
    n = len(t)
    if n < 2:
        return 0.0
    integrand = np.zeros(n)
    for i in range(n):
        qdot = P[i] / system.masses  # canonical relation p_i = m_i qdot_i
        integrand[i] = float(P[i] @ qdot) - system.hamiltonian(Q[i], P[i])
    return float(np.trapezoid(integrand, t)) if hasattr(np, "trapezoid") else float(np.trapz(integrand, t))


def max_abs_drift(H):
    """Max absolute deviation of a conserved quantity from its mean."""
    H = np.asarray(H, dtype=float)
    if len(H) == 0:
        return 0.0
    return float(np.max(np.abs(H - np.mean(H))))
