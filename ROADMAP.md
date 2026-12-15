# FizMatMod — Session Plan (new work)

**Scope:** turn `fizmatmod` from a research prototype into a lightweight, high-performance enterprise platform for modeling software-engineering dynamics as Hamiltonian systems.
**Structure:** Sessions 1–3 are done in the repo; Sessions 4–6 are the new work — **the simulation engine is the core**. Later: portfolio coupling, then UI and exports.
**Honesty note:** Sessions 1–3 are implemented and tested in the repository today ([done]). Sessions 4–6 and "Later" are planned, not built — nothing here is claimed as complete that is not in the repository today.

---

## Sessions 1–3 — done in the repo (context, not new work)

| Session | What it covered | Status |
|---------|------------------|--------|
| 1 — Solver core (Months 1–2) | Velocity Verlet, Ruth–Forest (4th order), energy invariants & action integral, PSD stiffness validation, SQLite persistence | [done] — `core/integrators.py`, `core/energy.py`, `core/model.py`, `api/db.py` |
| 2 — Calibration (Months 3–4) | Least-squares + Nelder–Mead calibration, noise-robust fitting (heteroscedastic weights), identifiability (Fisher information / Cramér–Rao), telemetry mapping | [done] — `core/calibration.py`, `core/telemetry.py`; docs in `docs/calibration.md` |
| 3 — API & plugins (Months 7–8) | FastAPI backend, SQLite/PostgreSQL persistence, TrackerAdapter contract + offline adapters (git_local, jira_mock, linear_mock) | [done] — `api/`, `plugins/`; docs planned |

---

## Session 4 — Nonlinear Hamiltonian + batched Ruth–Forest (new work)
**Hard problem:** integrate a *nonlinear* Hamiltonian — anharmonic wells (capacity saturation, quartic terms) and deadline forcing (time-dependent drive) — with a batched, vectorized symplectic scheme.
**Scale:** one project = 5 coupled coordinates; one quarter = 13 weeks at `dt=0.05` → **260 steps**. The engine must integrate a **1000-member Monte Carlo ensemble** (each member = one full 5-coordinate trajectory over one quarter) in **< 50 ms on a single core** (4 cores, no GPU).
**Checks:**
- *Linear limit (exact reference):* with anharmonic terms off, diagonalize `K` and match the exact analytic eigenmode solution (ω_i = √λ_i) to ~1e-10 relative error. `pytest tests/test_batch.py -k eigenmode` (offline)
- *Nonlinear case (tight tolerance):* with anharmonic wells + forcing on, match tight-tolerance DOP853 (`rtol=1e-12, atol=1e-14`) to ~1e-8 relative error over one quarter. `pytest tests/test_batch.py -k dop853` (offline)

## Session 5 — Dissipation by operator splitting (new work)
**Hard problem:** add dissipation without breaking symplecticity — split the flow into a conservative part (Ruth–Forest) and a dissipative part (exact/Strang splitting), so each member stays time-reversible in the conservative limit and energy error stays bounded.
**Scale:** same as Session 4 — a **1000-member ensemble**, one quarter (260 steps), in **< 50 ms on a single core**.
**Checks:**
- *Conservative limit (dissipation off):* energy drift stays bounded (no linear growth) over 10⁶ steps. `pytest tests/test_batch.py -k energy_drift` (offline)
- *Reversibility:* integrate forward then backward; the state returns to its start within tolerance. `pytest tests/test_batch.py -k reversibility` (offline)
- *Dissipative case:* matches the DOP853 reference to ~1e-8 relative error over one quarter. `pytest tests/test_batch.py -k dissipation` (offline)

## Session 6 — Seeded Monte Carlo ensembles + profiling to the 50 ms budget (new work)
**Hard problem:** seeded perturbation of initial conditions and coupling constants; ensemble statistics must be reproducible bit-identically, and the whole 1000-member quarter must fit in < 50 ms on one core.
**Scale:** same as Sessions 4–5 — a **1000-member ensemble**, one quarter (260 steps), in **< 50 ms on a single core**.
**Checks:**
- *Bit-identical replay:* same seed → byte-identical output. `pytest tests/test_monte_carlo.py -k replay` (offline)
- *Performance:* 1000-member quarter (260 steps, `dt=0.05`) < 50 ms on one core; benchmark prints wall-clock time. `pytest tests/test_batch.py -k performance` (offline); benchmark script prints wall-clock time

---

## Later — portfolio coupling, then UI and exports
- **Portfolio coupling:** 10 teams × 5 coordinates = **50 coupled coordinates** over one quarter (260 steps) in < 50 ms on a single core; total energy conserved; coupling matrix PSD. `pytest tests/test_portfolio.py` (offline)
- **UI and exports:** PWA phase-space UI + reproducible executive forecast exports (unchanged from Months 9–12)

---

## Success bar — what "done" means for the new work
(a) Linear limit matches the exact eigenmode solution to ~1e-10 relative error — `pytest tests/test_batch.py -k eigenmode`
(b) Nonlinear case (anharmonic wells + forcing) matches DOP853 (`rtol=1e-12, atol=1e-14`) to ~1e-8 over one quarter — `pytest tests/test_batch.py -k dop853`
(c) Energy drift stays bounded over 10⁶ steps in the conservative limit — `pytest tests/test_batch.py -k energy_drift`
(d) Seeded ensemble replays bit-identically — `pytest tests/test_monte_carlo.py -k replay`
(e) 1000-member quarter (260 steps, `dt=0.05`) runs in under 50 ms on one core — `pytest tests/test_batch.py -k performance`

**Honesty note:** Sessions 1–3 are done in the repo; Sessions 4–6 and "Later" are planned, not built. Nothing here is claimed as complete that is not in the repository today.
