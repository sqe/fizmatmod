"""Telemetry-to-model calibration pipeline (M3.3).

Maps the committed synthetic telemetry columns onto the Hamiltonian model's
generalized coordinates and fits coupling/stiffness parameters with the same
engine used for synthetic observations.

Mapping (per team, over 12 months):

* ``features_deliveries`` -> q_1 (cumulative deployments-like count)
* ``toil_hours``          -> q_2 (cumulative toil hours)
* ``incidents``           -> q_3 (cumulative incidents)

The committed dataset has no resource-price or downtime columns, so the pipeline
fits a reduced 3-coordinate model (q_1..q_3) rather than the full 5-variable
platform model. The reduced system uses the default masses and stiffness weights
for those three coordinates (diag [1, 2, 4]) and the default couplings among
them (0.5 on (0,1), 0.75 on (0,2)); the couplings and stiffness weights are then
fitted by :func:`core.calibration.calibrate`.
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from .calibration import calibrate
from .model import HamiltonianSystem

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data" / "synthetic"
TEAMS = ["platform", "api-gateway", "web-frontend", "data-pipeline"]
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]

# Default reduced-model parameters (first three coordinates of the platform model).
REDUCED_MASSES = np.array([1.0, 1.0, 1.0])
REDUCED_STIFFNESS = np.array([1.0, 2.0, 4.0])
REDUCED_COUPLINGS = {(0, 1): 0.5, (0, 2): 0.75}

# Column -> model coordinate index (q_1..q_3).
COLUMN_MAP = {"features_delivered": 0, "toil_hours": 1, "incidents": 2}


def load_telemetry(team=None, data_dir=None):
    """Load the committed synthetic telemetry CSVs.

    Returns a dict with keys ``features``, ``toil_hours``, ``incidents`` (each a
    list of per-month rows for the requested team, or all teams if ``team`` is
    None). Rows are dicts with keys month, team, and the metric column(s).
    """
    data_dir = Path(data_dir) if data_dir else DEFAULT_DATA
    out = {}
    for name, key in (("features_deliveries", "features"), ("toil_hours", "toil_hours"), ("incidents", "incidents")):
        path = data_dir / f"{name}.csv"
        with open(path, newline="") as fh:
            rows = list(csv.DictReader(fh))
        if team is not None:
            rows = [r for r in rows if r["team"] == team]
        out[key] = rows
    return out


def build_observations(rows, team=None):
    """Build cumulative-coordinate observations from per-month telemetry rows.

    ``rows`` is a dict with keys ``features``, ``toil_hours`` and ``incidents``
    (each a list of per-month rows). Returns a dict with keys ``t``, ``q_obs``
    (array of shape (n_months, 3)) and ``q0``/``p0`` initial state.
    """
    features = rows["features"]
    toil = rows["toil_hours"]
    incidents = rows["incidents"]
    n = min(len(features), len(toil), len(incidents))
    if n == 0:
        raise ValueError("no telemetry rows found for the requested team")
    q_feat = np.cumsum([float(r["features_delivered"]) for r in features[:n]])
    q_toil = np.cumsum([float(r["toil_hours"]) for r in toil[:n]])
    q_inc = np.cumsum([float(r["incidents"]) for r in incidents[:n]])
    q_obs = np.column_stack([q_feat, q_toil, q_inc])
    t = np.arange(n, dtype=float)  # one time step per month
    q0 = q_obs[0].copy()
    if n > 1:
        # One time step per month (dt = 1.0), so p0 = m * (q_1 - q_0) / dt.
        p0 = REDUCED_MASSES * (q_obs[1] - q_obs[0])
    else:
        p0 = np.zeros(3)
    return {"t": t, "q_obs": q_obs, "q0": q0, "p0": p0}


def fit_from_telemetry(team=None, data_dir=None, unknowns=None, method="least_squares"):
    """Fit the reduced 3-coordinate model to committed synthetic telemetry.

    Parameters
    ----------
    team : str, optional
        Team name to fit (default: the first team in the dataset, 'platform').
        Pass a specific team name to fit that team only.
    data_dir : path-like, optional
        Directory containing the synthetic CSVs (default: data/synthetic).
    unknowns : list of str, optional
        Parameter names to fit (default: all stiffness_diag + couplings).
    method : 'least_squares' or 'nelder_mead'
        Optimizer to use.

    Returns
    -------
    dict with keys: team, params, cost, residuals, success, n_observations,
    system (reduced model dict). Residuals are weighted by per-coordinate scale
    (M4.1 heteroscedastic weighting), so they are O(1) rather than absolute units.
    """
    data_dir = Path(data_dir) if data_dir else DEFAULT_DATA
    rows = load_telemetry(team=team, data_dir=data_dir)
    if team is None:
        # Default to the first available team so a bare call does something useful.
        with open(data_dir / "toil_hours.csv", newline="") as fh:
            first_team = next(csv.DictReader(fh))["team"]
        rows = load_telemetry(team=first_team, data_dir=data_dir)
        team = first_team
    obs = build_observations(rows, team=team)
    system = HamiltonianSystem(masses=REDUCED_MASSES, stiffness_diag=REDUCED_STIFFNESS, couplings=dict(REDUCED_COUPLINGS))
    observations = [{"t": float(tk), "q": q.tolist()} for tk, q in zip(obs["t"], obs["q_obs"])]
    if unknowns is None:
        unknowns = [f"stiffness_diag[{i}]" for i in range(3)] + [f"couplings[{i}-{j}]" for (i, j) in REDUCED_COUPLINGS]
    # Per-coordinate heteroscedastic weighting (M4.1): each coordinate is scaled by
    # its own magnitude so the objective reflects relative error, not absolute scale.
    q_scale = np.maximum(np.abs(obs["q_obs"]).max(axis=0), 1e-3)
    sigma = np.repeat(q_scale[None, :], len(observations), axis=0)
    result = calibrate(system, observations, obs["q0"], obs["p0"], unknowns=unknowns, method=method, sigma=sigma)
    return {
        "team": team,
        "params": result["params"],
        "cost": result["cost"],
        "residuals": result["residuals"],
        "success": result["success"],
        "n_observations": result["n_observations"],
        "system": result["system"],
    }
