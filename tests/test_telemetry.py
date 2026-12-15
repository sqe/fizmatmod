"""M3.3 — telemetry-to-model calibration pipeline tests (offline)."""
import numpy as np
import pytest

from core.telemetry import (
    TEAMS, MONTHS, REDUCED_MASSES, REDUCED_STIFFNESS, REDUCED_COUPLINGS,
    load_telemetry, build_observations, fit_from_telemetry,
)


def test_load_telemetry_returns_all_teams():
    rows = load_telemetry()
    assert set(rows) == {"features", "toil_hours", "incidents"}
    for key in rows:
        assert len(rows[key]) == 48  # 4 teams x 12 months
        assert {r["team"] for r in rows[key]} == set(TEAMS)
        assert {r["month"] for r in rows[key]} == set(MONTHS)


def test_load_telemetry_filters_by_team():
    rows = load_telemetry(team="platform")
    for key in rows:
        assert len(rows[key]) == 12
        assert {r["team"] for r in rows[key]} == {"platform"}


def test_build_observations_shapes():
    rows = load_telemetry(team="platform")
    obs = build_observations(rows, team="platform")
    assert obs["t"].shape == (12,)
    assert obs["q_obs"].shape == (12, 3)
    assert obs["q0"].shape == (3,)
    assert obs["p0"].shape == (3,)
    # Cumulative coordinates must be non-decreasing for the synthetic dataset.
    assert np.all(np.diff(obs["q_obs"], axis=0) >= 0.0)


def test_fit_from_telemetry_finite_cost_and_bounded_residuals():
    # M3.3 acceptance criterion: finite cost and bounded residuals for the committed dataset.
    res = fit_from_telemetry(team="platform")
    assert np.isfinite(res["cost"])
    residuals = np.array(res["residuals"], dtype=float)
    assert np.all(np.isfinite(residuals))
    # Weighted residuals are O(1) by construction (per-coordinate scale weighting).
    assert np.max(np.abs(residuals)) < 5.0
    assert res["success"]
    assert res["n_observations"] == 12
    # The fitted system must be a valid reduced model (PSD stiffness matrix).
    assert res["system"] is not None
    assert len(res["system"]["masses"]) == 3
    assert len(res["system"]["stiffness_diag"]) == 3
    assert all(s > 0.0 for s in res["system"]["stiffness_diag"])


def test_fit_from_telemetry_all_teams():
    # Every committed team must fit with finite cost and bounded residuals.
    for team in TEAMS:
        res = fit_from_telemetry(team=team)
        assert np.isfinite(res["cost"]), team
        residuals = np.array(res["residuals"], dtype=float)
        assert np.all(np.isfinite(residuals)), team
        assert np.max(np.abs(residuals)) < 5.0, team
        assert res["success"], team
