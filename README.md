# FizMatMod

**Hamiltonian & Lagrangian dynamical modeling of software-engineering projects.**

FizMatMod treats a software project as a deterministic, conservative dynamical system. Project metrics — deployments, toil hours, incidents, resource price, downtime minutes — are the **generalized coordinates** `q_i`; their rates of change, weighted by an organizational inertia (mass) `m_i`, are the **canonical momenta** `p_i = m_i · q̇_i`. The project's total "energy" is the **Hamiltonian** `H = T + V`, and its evolution follows **Hamilton's equations**. This turns project management from a reactive exercise into a predictive, optimizable discipline.

> **Status:** research prototype + enterprise scaffold. The core solver, symplectic integrators, energy invariants, SQLite persistence and offline plugin adapters are implemented and tested. The full 1-year enterprise roadmap is in [`ROADMAP.md`](ROADMAP.md) — milestones marked **[scaffold]** are partially in place; milestones marked **[planned]** are future work.
>
> The formal, paper-style description of the model — motivation, derivation and worked examples — lives in [`rationale.md`](rationale.md) (the original project document, kept verbatim as the formal rationale for this framework).

---

## Mathematical formulation

### Generalized coordinates and momenta

| `q_i` | Metric | `p_i = m_i · q̇_i` |
|-------|--------|---------------------|
| `q_1` | Cumulative deployments (Deployment Frequency) | Deployment momentum |
| `q_2` | Cumulative toil hours (Operational Toil) | Toil momentum |
| `q_3` | Cumulative incidents (Incident Volume) | Incident momentum |
| `q_4` | Cumulative resource price (1000s of $) | Resource momentum |
| `q_5` | Cumulative downtime (minutes) | Downtime momentum |

### Kinetic and potential "energy"

```
T(p) = Σ_i p_i² / (2 m_i)
V(q) = ½ qᵀ K q        (K symmetric, positive semidefinite)
```

For the default 5-variable platform model: `K_diag = [1, 2, 4, 1, 10]` and couplings `K_12 = 0.5`, `K_13 = 0.75`, `K_35 = 0.25` (i.e. `V = ½q₁² + q₂² + 2q₃² + ½q₄² + 5q₅² + 0.5q₁q₂ + 0.75q₁q₃ + 0.25q₃q₅`).

### Hamiltonian and Hamilton's equations

```
H(q, p) = T(p) + V(q)
q̇_i  = ∂H/∂p_i = p_i / m_i
ṗ_i  = −∂H/∂q_i = −(K q)_i
```

### Lagrangian and phase-space action

```
L = T − V                       (Lagrangian)
L_ph = Σ p_i q̇_i − H           (phase-space Lagrangian)
S_ph = ∫ L_ph dt                (phase-space action — the principle of least action in phase space)
```

### Symplectic integrators (structure-preserving)

Both schemes preserve the phase-space 2-form `dp ∧ dq` and keep energy error bounded instead of drifting linearly:

- **Velocity Verlet (Störmer–Verlet)** — 2nd order, kick-drift-kick form.
- **Ruth–Forest (triple-jump)** — 4th order, `S(h) = Verlet(w₁·h) · Verlet(w₀·h) · Verlet(w₁·h)` with `s = 2^{1/3}`, `w₁ = 1/(2−s) ≈ 1.3512071919596578`, `w₀ = −s·w₁ ≈ −1.7024143839193153` (Ruth & Forest, Phys. Lett. A 265:333, 1999).

### Example (from the original paper)

Initial state `q(0) = [50, 100, 2, 80, 5]`, `p(0) = [7, −5, −0.2, 8, 0]`:
- `H(0) = T + V = 69.02 + 17160.5 = 17229.52`
- `ṗ(0) = [−101.5, −225, −46.75, −80, −50.5]` — momentum decays under the pull of potential energy (technical debt), while velocities stay high.

---

## Run it 100% offline in under 2 minutes

**Requirements:** Python 3.12+, `numpy`/`scipy`. No internet access required at any step.

```bash
git clone <this-repo> && cd fizmatmod
pip install -r requirements.txt          # numpy, scipy, fastapi, uvicorn (offline if pre-installed)
python3 -m pytest tests/                 # 31 unit tests, offline guard active
python3 scripts/run_api.py               # starts the API on 127.0.0.1:8765 (offline guard active)
# in another terminal:
curl http://127.0.0.1:8765/api/health    # {"status": "ok", ...}
```

Or run the full offline verification harness (tests + API smoke test + network audit + dataset determinism):

```bash
bash scripts/verify_offline.sh
```

---

## Repository layout

```
core/        Hamiltonian & Lagrangian dynamical solver, symplectic integrators, calibration engine
api/         FastAPI REST/WebSocket backend (SQLite default, PostgreSQL optional) + TrackerAdapter contract
plugins/     Offline synthetic adapters: git_local, jira_mock, linear_mock
web/         (planned) — mobile-first PWA scaffold; not yet implemented
data/synthetic/  Deterministic synthetic datasets (12 months × 4 teams) + mock exports
scripts/     generate_synthetic_data.py, verify_offline.sh, offline guard, network audit
tests/       pytest suite (core, calibration, API, plugins, data) — all offline
examples/    Headless figure reproduction (Agg backend)
plots/       Generated figures from the original paper
rationale.md Formal, paper-style description of the model (original project document)
ROADMAP.md   1-year enterprise plan: 12 monthly epics × 3 milestones = 36 milestones
```

---

## How the roadmap scales it into an enterprise system

See [`ROADMAP.md`](ROADMAP.md) for the full 12-month plan. In brief:

| Months | Epic | Status |
|--------|------|--------|
| 1–2 | Symplectic integration core (Velocity Verlet, Ruth–Forest), conservation-law invariants, stiffness handling, SQLite/PostgreSQL persistence | [scaffold] — core solver + integrators + energy invariants + SQLite are implemented and tested |
| 3–4 | Automated system identification & parameter calibration (least-squares + gradient-free) from historical event logs | [scaffold] — engine, telemetry mapping (M3.3), noise-robust fitting (M4.1) and identifiability (M4.2) implemented and tested; docs in `docs/calibration.md` |
| 5–6 | High-throughput nonlinear simulation engine (vectorized batched Ruth–Forest + operator splitting, sub-50ms Monte Carlo ensembles, lock-free ring buffers, optional Rust crate) | [planned] |
| 7–8 | Decoupled TrackerAdapter plugin SDK, schema normalization pipelines, offline deterministic adapters (git_local, jira_mock, linear_mock) | [scaffold] — contract + adapters implemented and tested; docs/contract tests planned |
| 9–10 | Lightweight desktop & mobile-first PWA phase-space UI (Canvas/WebGL, energy contours, shockwave sliders, Playwright viewport emulation) | [planned] |
| 11–12 | Enterprise multi-team portfolio coupling, scenario branching/diffing, burnout early-warning detectors, reproducible executive forecast exports | [planned] |

---

## Data policy

All datasets in `data/synthetic/` are **100% synthetic** — generated by a deterministic, seeded generator (`scripts/generate_synthetic_data.py`) with no real personal or company data, no credentials, and no external services. The `git_local` adapter parses a local repository's commit log at runtime (never committed); the committed `git_log.json` is fully synthetic.

## License

MIT — see [LICENSE](LICENSE).
