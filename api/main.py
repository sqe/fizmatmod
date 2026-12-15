"""FizMatMod REST/WebSocket backend.

Runs fully offline on 127.0.0.1 with SQLite by default (PostgreSQL optional via
DATABASE_URL). No external services, no credentials, no network calls.
"""
from __future__ import annotations

import asyncio
import json
import time

import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import plugins  # noqa: F401 - registers adapters on import
from api.adapters import get_adapter, list_adapters
from api.db import Database
from core.calibration import calibrate as run_calibrate
from core.energy import hamiltonian_drift, action_integral, max_abs_drift
from core.integrators import integrate
from core.model import platform_model

app = FastAPI(title="FizMatMod API", version="0.1.0")

app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])

DB = Database()


class SimulateRequest(BaseModel):
    q0: list[float] = Field(default_factory=lambda: [50, 100, 2, 80, 5])
    p0: list[float] = Field(default_factory=lambda: [7, -5, -0.2, 8, 0])
    t_span: list[float] = Field(default_factory=lambda: [0.0, 5.0])
    dt: float = Field(default=0.05, gt=0)
    integrator: str = Field(default="ruth_forest", pattern="^(velocity_verlet|ruth_forest)$")
    name: str = Field(default="simulation")


class CalibrateRequest(BaseModel):
    q0: list[float] = Field(default_factory=lambda: [50, 100, 2, 80, 5])
    p0: list[float] = Field(default_factory=lambda: [7, -5, -0.2, 8, 0])
    observations: list[dict] = Field(default_factory=list)
    unknowns: list[str] | None = Field(default=None)
    method: str = Field(default="least_squares", pattern="^(least_squares|nelder_mead)$")
    name: str = Field(default="calibration")


@app.get("/api/health")
def health():
    return {"status": "ok", "version": app.version, "time": time.time()}


@app.get("/api/state")
def state():
    sys = platform_model()
    q0, p0 = np.array([50.0, 100.0, 2.0, 80.0, 5.0]), np.array([7.0, -5.0, -0.2, 8.0, 0.0])
    return {"system": sys.to_dict(), "q0": q0.tolist(), "p0": p0.tolist(), "H0": sys.hamiltonian(q0, p0)}


@app.post("/api/simulate")
def simulate(req: SimulateRequest):
    sys = platform_model()
    q0, p0 = np.array(req.q0), np.array(req.p0)
    t_span = tuple(req.t_span)
    try:
        t, Q, P = integrate(sys, q0, p0, t_span, req.dt, method=req.integrator)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    H = hamiltonian_drift(sys, t, Q, P)
    result = {
        "t": t.tolist(),
        "q": Q.tolist(),
        "p": P.tolist(),
        "H": H.tolist(),
        "max_abs_drift": max_abs_drift(H),
        "action_integral": action_integral(sys, t, Q, P),
        "integrator": req.integrator,
    }
    DB.save_simulation(req.name, {"q0": req.q0, "p0": req.p0, "t_span": list(t_span), "dt": req.dt, "integrator": req.integrator}, {"max_abs_drift": result["max_abs_drift"], "action_integral": result["action_integral"]})
    return result


@app.post("/api/calibrate")
def calibrate_endpoint(req: CalibrateRequest):
    sys = platform_model()
    try:
        result = run_calibrate(sys, req.observations, np.array(req.q0), np.array(req.p0), unknowns=req.unknowns, method=req.method)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    DB.save_calibration(req.name, {"q0": req.q0, "p0": req.p0, "method": req.method, "unknowns": req.unknowns}, {"params": result["params"], "cost": result["cost"], "success": result["success"]})
    return result


@app.get("/api/adapters")
def adapters():
    return {"adapters": list_adapters()}


@app.get("/api/adapters/{name}/snapshot")
def adapter_snapshot(name: str, limit: int = 50):
    try:
        adapter = get_adapter(name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    snap = adapter.snapshot(limit=limit)
    DB.save_adapter_snapshot(name, {"source": snap.get("source"), "n_items": len(snap.get("items", []))})
    return snap


@app.get("/api/simulations")
def simulations():
    return {"simulations": DB.list_simulations(limit=20)}


@app.get("/api/calibrations")
def calibrations():
    return {"calibrations": DB.list_calibrations(limit=20)}


@app.websocket("/ws/simulate")
async def ws_simulate(websocket: WebSocket):
    await websocket.accept()
    try:
        data = await websocket.receive_text()
        req = SimulateRequest(**json.loads(data))
        sys = platform_model()
        q0, p0 = np.array(req.q0), np.array(req.p0)
        t_span = tuple(req.t_span)
        t, Q, P = integrate(sys, q0, p0, t_span, req.dt, method=req.integrator)
        for i in range(len(t)):
            await websocket.send_text(json.dumps({"t": float(t[i]), "q": Q[i].tolist(), "p": P[i].tolist()}))
            await asyncio.sleep(0.01)
        await websocket.send_text(json.dumps({"done": True}))
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        await websocket.send_text(json.dumps({"error": str(exc)}))
    finally:
        try:
            await websocket.close()
        except Exception:
            pass

