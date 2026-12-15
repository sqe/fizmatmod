"""Symplectic numerical integrators for separable Hamiltonian systems.

Both schemes are symplectic (they preserve the phase-space 2-form dp ^ dq) and
time-reversible, which is what makes them suitable for long-horizon project
forecasting: energy error stays bounded instead of drifting linearly.

* ``velocity_verlet`` -- Störmer–Verlet / leapfrog, 2nd order.
* ``ruth_forest``     -- the classic 4th-order triple-jump composition
  (Ruth & Forest, Phys. Lett. A 265:333, 1999; independently Creutz & Gocksch
  1989 / Suzuki 1990 / Yoshida 1990). With s = 2^(1/3):
        w1 = 1 / (2 - s)   ~= 1.3512071919596578
        w0 = -s * w1       ~= -1.7024143839193153
  and S(h) = Verlet(w1*h) . Verlet(w0*h) . Verlet(w1*h).
"""
from __future__ import annotations

import numpy as np

_S = 2.0 ** (1.0 / 3.0)           # s
_W1 = 1.0 / (2.0 - _S)            # ~= 1.3512071919596578
_W0 = -_S * _W1                   # ~= -1.7024143839193153


def _verlet_step(system, q, p, h):
    """One Störmer–Verlet (kick-drift-kick) step for H = T(p) + V(q)."""
    q = np.asarray(q, dtype=float)
    p = np.asarray(p, dtype=float)
    half_h = 0.5 * h
    p_half = p - half_h * system.grad_potential(q)
    q_new = q + h * (p_half / system.masses)
    p_new = p_half - half_h * system.grad_potential(q_new)
    return q_new, p_new


def velocity_verlet(system, q0, p0, t_span, dt):
    """Integrate with the 2nd-order Störmer–Verlet scheme. Returns (t, Q, P)."""
    q0 = np.asarray(q0, dtype=float)
    p0 = np.asarray(p0, dtype=float)
    t_span = np.asarray(t_span, dtype=float)
    n_steps = int(round((t_span[-1] - t_span[0]) / dt))
    if n_steps < 1:
        raise ValueError("t_span must span at least one step of dt")
    t = np.linspace(t_span[0], t_span[-1], n_steps + 1)
    Q = np.zeros((n_steps + 1, system.n))
    P = np.zeros((n_steps + 1, system.n))
    q, p = q0.copy(), p0.copy()
    Q[0], P[0] = q, p
    for i in range(1, n_steps + 1):
        q, p = _verlet_step(system, q, p, dt)
        Q[i], P[i] = q, p
    return t, Q, P


def ruth_forest(system, q0, p0, t_span, dt):
    """Integrate with the 4th-order Ruth–Forest triple-jump scheme. Returns (t, Q, P)."""
    q0 = np.asarray(q0, dtype=float)
    p0 = np.asarray(p0, dtype=float)
    t_span = np.asarray(t_span, dtype=float)
    n_steps = int(round((t_span[-1] - t_span[0]) / dt))
    if n_steps < 1:
        raise ValueError("t_span must span at least one step of dt")
    t = np.linspace(t_span[0], t_span[-1], n_steps + 1)
    Q = np.zeros((n_steps + 1, system.n))
    P = np.zeros((n_steps + 1, system.n))
    q, p = q0.copy(), p0.copy()
    Q[0], P[0] = q, p
    for i in range(1, n_steps + 1):
        q, p = _verlet_step(system, q, p, _W1 * dt)
        q, p = _verlet_step(system, q, p, _W0 * dt)
        q, p = _verlet_step(system, q, p, _W1 * dt)
        Q[i], P[i] = q, p
    return t, Q, P


INTEGRATORS = {"velocity_verlet": velocity_verlet, "ruth_forest": ruth_forest}


def integrate(system, q0, p0, t_span, dt, method="velocity_verlet"):
    """Dispatch to a named symplectic integrator. Returns (t, Q, P)."""
    if method not in INTEGRATORS:
        raise ValueError(f"unknown integrator {method!r}; choose from {sorted(INTEGRATORS)}")
    return INTEGRATORS[method](system, q0, p0, t_span, dt)
