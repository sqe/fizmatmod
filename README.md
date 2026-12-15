# FizMatMod

**Hamiltonian & Lagrangian dynamical modeling of software-engineering projects.**

FizMatMod treats a software project as a deterministic, conservative dynamical system. Project metrics — deployments, toil hours, incidents, resource price, downtime minutes — are the **generalized coordinates** `q_i`; their rates of change, weighted by an organizational inertia (mass) `m_i`, are the **canonical momenta** `p_i = m_i · q̇_i`. The project's total "energy" is the **Hamiltonian** `H = T + V`, and its evolution follows **Hamilton's equations**. This turns project management from a reactive exercise into a predictive, optimizable discipline.

> **Status:** research prototype + enterprise scaffold. Sessions 1–3 (solver core, calibration, API & plugins) are implemented and tested. Sessions 4–6 — the nonlinear simulation engine (batched Ruth–Forest + operator splitting, seeded Monte Carlo ensembles) — are planned in [`ROADMAP.md`](ROADMAP.md); nothing here is claimed as complete that is not in the repository today.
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
ROADMAP.md   Session plan (Sessions 1–3 done; Sessions 4–6 = the new work)
```

---

## How the roadmap scales it into an enterprise system

See [`ROADMAP.md`](ROADMAP.md) for the full session plan. In brief:

| Sessions | Epic | Status |
|----------|------|--------|
| 1–3 | Solver core (Velocity Verlet, Ruth–Forest), calibration (least-squares + Nelder–Mead, identifiability), API & plugins | [done] — implemented and tested in the repo today |
| 4–6 | **Nonlinear simulation engine** — batched Ruth–Forest + operator splitting for dissipation, seeded Monte Carlo ensembles (1000-member quarter in < 50 ms on one core) | [planned] — the new work; see Success bar below |
| Later | Portfolio coupling (10 teams × 5 = 50 coupled coordinates under the same budget), then UI and exports | [planned] |

**Success bar (new work):** (a) linear limit matches the exact eigenmode solution to ~1e-10 relative error; (b) nonlinear case (anharmonic wells + forcing) matches DOP853 (`rtol=1e-12, atol=1e-14`) to ~1e-8 over one quarter; (c) energy drift stays bounded over 10⁶ steps in the conservative limit; (d) seeded ensemble replays bit-identically; (e) 1000-member quarter (260 steps, `dt=0.05`) runs in under 50 ms on one core.

---

## Data policy

All datasets in `data/synthetic/` are **100% synthetic** — generated by a deterministic, seeded generator (`scripts/generate_synthetic_data.py`) with no real personal or company data, no credentials, and no external services. The `git_local` adapter parses a local repository's commit log at runtime (never committed); the committed `git_log.json` is fully synthetic.

## License

MIT — see [LICENSE](LICENSE).
