"""FizMatMod core: Hamiltonian/Lagrangian dynamical solver, symplectic integrators, calibration."""
from .model import HamiltonianSystem, platform_model, METRIC_NAMES, DEFAULT_MASSES, DEFAULT_STIFFNESS, DEFAULT_COUPLINGS
from .integrators import velocity_verlet, ruth_forest, integrate, INTEGRATORS
from .energy import hamiltonian_drift, action_integral, max_abs_drift
from .calibration import calibrate, identifiability, inject_noise
from .telemetry import load_telemetry, build_observations, fit_from_telemetry

__all__ = [
    "HamiltonianSystem", "platform_model", "METRIC_NAMES", "DEFAULT_MASSES", "DEFAULT_STIFFNESS", "DEFAULT_COUPLINGS",
    "velocity_verlet", "ruth_forest", "integrate", "INTEGRATORS",
    "hamiltonian_drift", "action_integral", "max_abs_drift",
    "calibrate", "identifiability", "inject_noise",
    "load_telemetry", "build_observations", "fit_from_telemetry",
]
