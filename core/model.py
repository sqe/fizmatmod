"""Hamiltonian & Lagrangian dynamical model for software-engineering telemetry.

The project is treated as a deterministic, conservative dynamical system whose
generalized coordinates ``q`` are cumulative platform metrics (deployments, toil
hours, incidents, resource price, downtime minutes) and whose canonical momenta
``p_i = m_i * qdot_i`` are the rates of change weighted by an organizational
inertia (mass) ``m_i``.

The Hamiltonian is separable, ``H(q, p) = T(p) + V(q)`` with

    T(p) = sum_i p_i^2 / (2 m_i)
    V(q) = 1/2 q^T K q           (K symmetric, positive semidefinite)

and the Lagrangian is ``L = T - V``. Hamilton's equations are then

    qdot_i =  dH/dp_i = p_i / m_i
    pdot_i = -dH/dq_i = -(K q)_i
"""
from __future__ import annotations

import numpy as np

# Default 5-variable platform model from the original FizMatMod formulation.
DEFAULT_MASSES = np.array([1.0, 1.0, 1.0, 1.0, 1.0])
DEFAULT_STIFFNESS = np.array([1.0, 2.0, 4.0, 1.0, 10.0])
DEFAULT_COUPLINGS = {(0, 1): 0.5, (0, 2): 0.75, (2, 4): 0.25}
METRIC_NAMES = ["deployments", "toil_hours", "incidents", "resource_price", "downtime_minutes"]


class HamiltonianSystem:
    """A separable, quadratic-potential Hamiltonian system."""

    def __init__(self, masses=None, stiffness_diag=None, couplings=None):
        masses = np.asarray(masses if masses is not None else DEFAULT_MASSES, dtype=float)
        stiffness = np.asarray(stiffness_diag if stiffness_diag is not None else DEFAULT_STIFFNESS, dtype=float)
        if masses.shape != stiffness.shape:
            raise ValueError("masses and stiffness_diag must have the same shape")
        self.masses = masses
        self.stiffness_diag = stiffness
        n = len(masses)
        self.couplings: dict[tuple[int, int], float] = {}
        for (i, j), c in (couplings if couplings is not None else DEFAULT_COUPLINGS).items():
            i, j = int(i), int(j)
            if not (0 <= i < n and 0 <= j < n and i != j):
                raise ValueError(f"invalid coupling index pair ({i}, {j}) for n={n}")
            if i > j:
                i, j = j, i
            self.couplings[(i, j)] = float(c)
        # Build the full symmetric stiffness matrix K.
        self.K = np.diag(stiffness)
        for (i, j), c in self.couplings.items():
            self.K[i, j] += c
            self.K[j, i] += c
        # Validate positive semidefiniteness (soft check; warn only).
        eigvals = np.linalg.eigvalsh(self.K)
        if eigvals.min() < -1e-12:
            raise ValueError(f"stiffness matrix K is not positive semidefinite (min eigenvalue {eigvals.min():.3g})")
        self.n = n

    # ------------------------------------------------------------------ math
    def potential(self, q) -> float:
        """Potential energy V(q) = 1/2 q^T K q."""
        q = np.asarray(q, dtype=float)
        return 0.5 * float(q @ self.K @ q)

    def grad_potential(self, q) -> np.ndarray:
        """Gradient of the potential energy, dV/dq = K q."""
        return self.K @ np.asarray(q, dtype=float)

    def kinetic(self, p) -> float:
        """Kinetic energy T(p) = sum_i p_i^2 / (2 m_i)."""
        p = np.asarray(p, dtype=float)
        return float(np.sum(p ** 2 / (2.0 * self.masses)))

    def hamiltonian(self, q, p) -> float:
        """Total Hamiltonian H = T + V (the conserved 'energy' of the project)."""
        return self.kinetic(p) + self.potential(q)

    def lagrangian(self, q, qd, p=None) -> float:
        """Lagrangian L = T - V.

        ``qd`` is the generalized velocity; if ``p`` is not given it is derived
        from the canonical relation p_i = m_i * qd_i.
        """
        q = np.asarray(q, dtype=float)
        qd = np.asarray(qd, dtype=float)
        if p is None:
            p = self.masses * qd
        else:
            p = np.asarray(p, dtype=float)
        return self.kinetic(p) - self.potential(q)

    def equations_of_motion(self, q, p):
        """Return (qdot, pdot) from Hamilton's equations."""
        q = np.asarray(q, dtype=float)
        p = np.asarray(p, dtype=float)
        qdot = p / self.masses
        pdot = -self.grad_potential(q)
        return qdot, pdot

    def hamiltonian_gradient(self, q, p):
        """Return (dH/dq, dH/dp)."""
        q = np.asarray(q, dtype=float)
        p = np.asarray(p, dtype=float)
        dHdq = self.grad_potential(q)
        dHdp = p / self.masses  # dT/dp_i = p_i / m_i
        return dHdq, dHdp

    # ------------------------------------------------------------- helpers
    def initial_state(self, q0, p0):
        """Validate and return a (q, p) pair as float arrays."""
        q = np.asarray(q0, dtype=float)
        p = np.asarray(p0, dtype=float)
        if q.shape != (self.n,) or p.shape != (self.n,):
            raise ValueError(f"expected q and p of shape ({self.n},)")
        return q, p

    def to_dict(self) -> dict:
        return {
            "masses": self.masses.tolist(),
            "stiffness_diag": self.stiffness_diag.tolist(),
            "couplings": {f"{i}-{j}": c for (i, j), c in self.couplings.items()},
            "metric_names": METRIC_NAMES[: self.n] if len(METRIC_NAMES) >= self.n else [f"q{i}" for i in range(self.n)],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "HamiltonianSystem":
        couplings = {}
        for key, c in (d.get("couplings") or {}).items():
            i, j = key.split("-")
            couplings[(int(i), int(j))] = float(c)
        return cls(masses=d.get("masses"), stiffness_diag=d.get("stiffness_diag"), couplings=couplings)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"HamiltonianSystem(n={self.n}, masses={self.masses.tolist()}, K_diag={self.stiffness_diag.tolist()})"


def platform_model(masses=None, stiffness_diag=None, couplings=None) -> HamiltonianSystem:
    """The default 5-variable platform-engineering model from the original paper."""
    return HamiltonianSystem(masses=masses, stiffness_diag=stiffness_diag, couplings=couplings)
