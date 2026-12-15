import json
from fastapi.testclient import TestClient

from api.main import app, DB

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "ok"


def test_state():
    r = client.get("/api/state")
    assert r.status_code == 200
    d = r.json()
    assert "system" in d and "H0" in d
    assert abs(d["H0"] - 17229.52) < 1e-3


def test_simulate():
    r = client.post("/api/simulate", json={"q0": [50, 100, 2, 80, 5], "p0": [7, -5, -0.2, 8, 0], "t_span": [0, 1], "dt": 0.05, "integrator": "ruth_forest"})
    assert r.status_code == 200
    d = r.json()
    assert "t" in d and "q" in d and "p" in d
    assert len(d["t"]) > 1
    assert d["max_abs_drift"] < 0.05
    assert d["action_integral"] is not None


def test_simulate_invalid_integrator():
    r = client.post("/api/simulate", json={"q0": [50, 100, 2, 80, 5], "p0": [7, -5, -0.2, 8, 0], "t_span": [0, 1], "dt": 0.05, "integrator": "euler"})
    assert r.status_code == 422  # pydantic pattern validation rejects it


def test_adapters_list():
    r = client.get("/api/adapters")
    assert r.status_code == 200
    names = {a["name"] for a in r.json()["adapters"]}
    assert {"git_local", "jira_mock", "linear_mock"} <= names


def test_adapter_snapshot():
    r = client.get("/api/adapters/jira_mock/snapshot")
    assert r.status_code == 200
    d = r.json()
    assert d["adapter"] == "jira_mock"
    assert len(d["items"]) > 0


def test_adapter_snapshot_unknown():
    r = client.get("/api/adapters/nonexistent_adapter/snapshot")
    assert r.status_code == 404


def test_calibrate():
    r = client.post("/api/calibrate", json={
        "q0": [50, 100, 2, 80, 5], "p0": [7, -5, -0.2, 8, 0],
        "observations": [{"t": 0.5, "q": [52.5, 95.0, 1.8, 84.0, 4.6]}],
        "unknowns": ["couplings[0-1]"], "method": "least_squares",
    })
    assert r.status_code == 200
    d = r.json()
    assert "params" in d and "cost" in d
