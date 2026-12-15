# FizMatMod — 1-Year Enterprise Roadmap

**Scope:** turn `fizmatmod` from a research prototype into a lightweight, high-performance enterprise platform for modeling software-engineering dynamics as Hamiltonian systems.
**Structure:** 12 monthly epics (Months 1–12), each with **3 milestones** = **36 milestones total**. Every milestone is ≥ 3–5 hours of deep engineering work with explicit deliverables, mathematical/architectural acceptance criteria, and offline verification steps (pytest / cargo test / Playwright).
**Honesty note:** the current repository already contains a working scaffold (core solver, symplectic integrators, energy invariants, SQLite persistence, TrackerAdapter + offline plugins). Milestones marked **[scaffold]** are partially in place; milestones marked **[planned]** are future work. Nothing here is claimed as complete that is not in the repository today.

---

## Month 1 — Symplectic Integration Core (Velocity Verlet)
**Epic goal:** a correct, symplectic 2nd-order integrator as the foundation of every downstream feature.

### M1.1 — Velocity Verlet (Störmer–Verlet) integrator
- **Deliverables:** `core/integrators.py::velocity_verlet`; kick-drift-kick form for separable `H = T(p) + V(q)`; unit tests.
- **Acceptance criteria:** energy drift over 5 weeks with `dt=0.05` is < 1e-2 relative to H₀; trajectory matches a fine-grained reference within `dt` tolerance.
- **Verification:** `pytest tests/test_core.py -k velocity_verlet` (offline).
- **Status:** [scaffold] — implemented and tested in `core/integrators.py`.

### M1.2 — Conservation-law invariants & action integral
- **Deliverables:** `core/energy.py` — Hamiltonian drift, phase-space action integral `S_ph = ∫(p·q̇ − H)dt`, max-abs drift metric.
- **Acceptance criteria:** `S_ph` is finite and bounded along a trajectory; Hamiltonian drift stays bounded (no linear growth) over 5 weeks.
- **Verification:** `pytest tests/test_core.py -k action` (offline).
- **Status:** [scaffold] — implemented and tested in `core/energy.py`.

### M1.3 — Stiffness handling & positive-semidefinite validation
- **Deliverables:** stiffness matrix `K` construction with positive-semidefinite validation; clear error on negative eigenvalues.
- **Acceptance criteria:** `HamiltonianSystem` raises `ValueError` for a non-PSD stiffness matrix; default platform model (K diag [1,2,4,1,10]) passes.
- **Verification:** `pytest tests/test_core.py -k stiffness` (offline).
- **Status:** [scaffold] — implemented in `core/model.py` (PSD check via `eigvalsh`).

## Month 2 — Ruth–Forest 4th-Order Integrator & Persistence
**Epic goal:** a high-accuracy 4th-order symplectic integrator and durable time-series state storage.

### M2.1 — Ruth–Forest (triple-jump) 4th-order integrator
- **Deliverables:** `core/integrators.py::ruth_forest` with exact coefficients `w1 = 1/(2−2^{1/3})`, `w0 = −2^{1/3}·w1` (Ruth & Forest, Phys. Lett. A 265:333, 1999); accuracy comparison vs Velocity Verlet.
- **Acceptance criteria:** energy drift over 5 weeks with `dt=0.05` is < 1e-4 relative to H₀; final-state error vs a fine reference is strictly smaller than Velocity Verlet's.
- **Verification:** `pytest tests/test_core.py -k ruth_forest` (offline).
- **Status:** [scaffold] — implemented and tested in `core/integrators.py`.

### M2.2 — SQLite time-series state persistence
- **Deliverables:** `api/db.py` — SQLite schema (simulations, calibration_runs, adapter_snapshots); save/list API.
- **Acceptance criteria:** a simulation can be saved and listed back; schema is idempotent (`CREATE TABLE IF NOT EXISTS`).
- **Verification:** `pytest tests/test_api.py -k simulate` (offline); `scripts/verify_offline.sh` step 2.
- **Status:** [scaffold] — implemented in `api/db.py` and exercised by the API tests.

### M2.3 — PostgreSQL backend (optional, via DATABASE_URL)
- **Deliverables:** `api/db.py` PostgreSQL path via `psycopg`; same schema with JSONB columns; connection-string handling.
- **Acceptance criteria:** the same save/list API works against PostgreSQL when `DATABASE_URL` is set and `psycopg` is importable; SQLite remains the default.
- **Verification:** `pytest tests/test_api.py` with `DATABASE_URL=postgresql://...` (offline, if a local PostgreSQL is available); otherwise documented as optional.
- **Status:** [planned] — SQLite path is in place; PostgreSQL path is scaffolded but not yet exercised against a live server.

## Month 3 — System Identification: Least-Squares Calibration
**Epic goal:** infer coupling constants and stiffness weights from historical event logs.

### M3.1 — Least-squares calibration engine
- **Deliverables:** `core/calibration.py::calibrate` with `method="least_squares"` (scipy trf); parameter bounds (stiffness > 0, couplings bounded).
- **Acceptance criteria:** recovers a known coupling constant (0.5) from synthetic observations within 0.05 absolute error; residuals < 1e-10 on noiseless data.
- **Verification:** `pytest tests/test_calibration.py -k least_squares` (offline).
- **Status:** [scaffold] — implemented and tested in `core/calibration.py`.

### M3.2 — Gradient-free calibration (Nelder–Mead)
- **Deliverables:** `method="nelder_mead"` path in the same engine; comparison against least-squares on identical data.
- **Acceptance criteria:** Nelder–Mead converges to a finite cost on the same synthetic observations; result is reported with `success` flag.
- **Verification:** `pytest tests/test_calibration.py -k nelder_mead` (offline).
- **Status:** [scaffold] — implemented and tested in `core/calibration.py`.

### M3.3 — Calibration from real synthetic telemetry (toil friction, incident damping)
- **Deliverables:** calibration pipeline that maps telemetry columns (toil hours, incidents) onto model parameters; documented mapping.
- **Acceptance criteria:** given the committed synthetic telemetry (`data/synthetic/*.csv`), the pipeline produces a fitted parameter set with finite cost and bounded residuals; documented in `docs/calibration.md`.
- **Verification:** `pytest tests/test_calibration.py -k telemetry` (offline); manual run of `scripts/verify_offline.sh` step 1.
- **Status:** [scaffold] — implemented and tested in `core/telemetry.py`; docs in `docs/calibration.md`.

## Month 4 — Calibration Hardening & Validation
**Epic goal:** make calibration trustworthy enough to drive decisions.

### M4.1 — Noise-robust calibration (least squares with heteroscedastic weights)
- **Deliverables:** weighted least-squares objective (per-observation sigma); noise injection in synthetic observations.
- **Acceptance criteria:** with 5% Gaussian noise on observations, the fitted coupling is within 0.1 of truth; cost decreases monotonically with more observations.
- **Verification:** `pytest tests/test_calibration.py -k noise` (offline).
- **Status:** [scaffold] — implemented and tested in `core/calibration.py` (weighted least squares + `inject_noise`); docs in `docs/calibration.md`.

### M4.2 — Identifiability analysis & parameter confidence intervals
- **Deliverables:** Jacobian/Fisher information estimate at the optimum; per-parameter standard errors.
- **Acceptance criteria:** confidence intervals are finite and shrink as observations increase; documented in `docs/calibration.md`.
- **Verification:** `pytest tests/test_calibration.py -k identifiability` (offline).
- **Status:** [scaffold] — implemented and tested in `core/calibration.py` (Fisher information / Cramér–Rao); docs in `docs/calibration.md`.

### M4.3 — Calibration API endpoint hardening
- **Deliverables:** `/api/calibrate` with input validation, error handling, and persistence of calibration runs.
- **Acceptance criteria:** invalid observations return HTTP 400 with a clear message; successful runs are persisted and listed via `/api/calibrations`.
- **Verification:** `pytest tests/test_api.py -k calibrate` (offline); `scripts/verify_offline.sh` step 2.
- **Status:** [scaffold] — endpoint exists and is tested; hardening (validation, persistence listing) is partially done.

## Month 5 — High-Throughput Nonlinear Simulation Engine (Vectorized Core)
**Epic goal:** sub-50ms multi-quarter Monte Carlo perturbation ensembles on a nonlinear (anharmonic + damped) Hamiltonian system.

**Concrete definition of "high-throughput" (Session 4+):** one project = 5 coupled coordinates; one quarter = 13 weeks at `dt=0.05` → **260 steps**. The engine target is a **1000-member Monte Carlo ensemble** (each member = one full 5-coordinate trajectory over one quarter) completing in **< 50 ms on a single core** (4 cores, no GPU). Portfolio extension (Month 11): **10 teams × 5 coordinates = 50 coupled coordinates** over one quarter in < 50 ms on a single core.

**Hard problem (Sessions 4+):** the engine must integrate a *nonlinear* Hamiltonian — anharmonic wells (capacity saturation, quartic terms), deadline forcing (time-dependent drive) and dissipation — with a batched, vectorized symplectic scheme. The conservative part (anharmonic wells + forcing) is integrated with Ruth–Forest; the dissipative part is handled by operator splitting (Strang/Lie), so each member stays time-reversible in the conservative limit and energy error stays bounded.

**Reference that proves the engine is right:**
- *Linear limit (exact):* with anharmonic terms off, the model is quadratic — diagonalize `K` (symmetric PSD) and each mode is a harmonic oscillator with `ω_i = √λ_i` and exact `q(t), p(t)`. The vectorized engine must match the exact analytic eigenmode solution to ~1e-10 relative error.
- *Nonlinear case (tight tolerance):* with anharmonic wells + forcing on, the engine must match a tight-tolerance DOP853 reference (`rtol=1e-12, atol=1e-14`) to ~1e-8 relative error over one quarter.
- *Secondary checks:* energy drift stays bounded (no linear growth) over 10⁶ steps in the conservative limit; a seeded Monte Carlo ensemble replays bit-identically (same seed → same output).

### M5.1 — Vectorized batch simulation, nonlinear extension (numpy)
- **Deliverables:** `core/batch.py` — vectorized Ruth–Forest over an ensemble of initial conditions (shape `(N, n)`) for the nonlinear Hamiltonian; operator-splitting integrator for the dissipative part.
- **Acceptance criteria:** 1000-member ensemble over one quarter (13 weeks, `dt=0.05` → 260 steps) completes in < 50 ms on a single core; matches per-member scalar integration within tolerance and the exact analytic eigenmode solution to ~1e-10 relative error in the linear limit; matches tight-tolerance DOP853 (`rtol=1e-12, atol=1e-14`) to ~1e-8 relative error in the nonlinear case.
- **Verification:** `pytest tests/test_batch.py` (offline); benchmark script prints wall-clock time.
- **Status:** [planned].

### M5.2 — Monte Carlo perturbation ensembles (burnout/instability scenarios)
- **Deliverables:** `core/monte_carlo.py` — seeded perturbation of initial conditions and coupling constants; distribution of outcomes (energy drift, trajectory spread).
- **Acceptance criteria:** ensemble statistics are reproducible (same seed → bit-identical output); energy drift distribution is bounded and reported.
- **Verification:** `pytest tests/test_monte_carlo.py` (offline); benchmark script prints wall-clock time.
- **Status:** [planned].

### M5.3 — Lock-free ring buffer for live simulation streaming
- **Deliverables:** `core/ring_buffer.py` — lock-free single-producer/single-consumer ring buffer for streaming trajectory points to the WebSocket.
- **Acceptance criteria:** 10k pushes/pops with no data loss or duplication; memory bounded by buffer capacity.
- **Verification:** `pytest tests/test_ring_buffer.py` (offline); WebSocket streaming test in `tests/test_api.py -k ws`.
- **Status:** [planned].

## Month 6 — Rust/C-Extension Acceleration (Optional) & Benchmarking
**Epic goal:** a native hot path for the simulation engine, with honest benchmarks.

### M6.1 — Rust crate for the symplectic integrator (`core/rust/`)
- **Deliverables:** `Cargo.toml` + `src/lib.rs` implementing Velocity Verlet and Ruth–Forest; PyO3 bindings (optional).
- **Acceptance criteria:** `cargo test` passes offline; Rust output matches the Python reference within 1e-10 relative error.
- **Verification:** `cargo test` (offline); `pytest tests/test_rust_bindings.py` if PyO3 is available.
- **Status:** [planned] — no Rust crate exists yet; this is the first milestone that introduces one.

### M6.2 — Benchmark harness & regression gates
- **Deliverables:** `benchmarks/` — wall-clock benchmarks for scalar, vectorized and Rust paths; CI gate on regression.
- **Acceptance criteria:** benchmark script runs offline and prints a table; regression gate fails if the vectorized path is > 2× slower than baseline.
- **Verification:** `python3 benchmarks/run_benchmarks.py` (offline); output committed to `docs/benchmarks.md`.
- **Status:** [planned].

### M6.3 — Sub-50ms multi-quarter Monte Carlo (acceptance gate)
- **Deliverables:** acceptance test for the Month 5–6 performance target.
- **Acceptance criteria:** 1000-member ensemble over one quarter (13 weeks, `dt=0.05` → 260 steps) completes in < 50 ms on the target hardware (4 cores, no GPU); documented with measured numbers and proven against the exact analytic eigenmode solution in the linear limit and tight-tolerance DOP853 (`rtol=1e-12, atol=1e-14`) in the nonlinear case (see Month 5).
- **Verification:** `pytest tests/test_batch.py -k performance` (offline); benchmark output in `docs/benchmarks.md`.
- **Status:** [planned] — depends on M5.1 and M6.1.

## Month 7 — TrackerAdapter Plugin SDK & Normalization Pipeline
**Epic goal:** a decoupled, contract-tested plugin SDK for tracker data.

### M7.1 — TrackerAdapter contract & registry (SDK)
- **Deliverables:** `api/adapters.py` — abstract contract, registry decorator, validation; documented in `docs/plugin_sdk.md`.
- **Acceptance criteria:** every registered adapter passes `validate()`; unknown adapter names return HTTP 404.
- **Verification:** `pytest tests/test_plugins.py` (offline); `scripts/verify_offline.sh` step 2.
- **Status:** [scaffold] — implemented in `api/adapters.py` and tested.

### M7.2 — Schema normalization pipeline (Jira/Linear → common schema)
- **Deliverables:** `plugins/jira_mock.py`, `plugins/linear_mock.py` — normalize raw exports to the common schema (id, title, status/state, priority, team).
- **Acceptance criteria:** normalized items have `id` and `title`; team names match the synthetic dataset's teams.
- **Verification:** `pytest tests/test_plugins.py -k mock` (offline).
- **Status:** [scaffold] — implemented and tested; normalization docs are not yet written.

### M7.3 — Offline deterministic adapters (git_local, jira_mock, linear_mock)
- **Deliverables:** `plugins/git_local.py` — parses a local git repository's commit log; no network, no credentials.
- **Acceptance criteria:** parses a temp repo's commits; never touches the network (enforced by `scripts/offline_guard.py`); committed synthetic git log is fully synthetic (no real author data).
- **Verification:** `pytest tests/test_plugins.py -k git` (offline); `scripts/check_no_network.py`.
- **Status:** [scaffold] — implemented and tested; the committed `git_log.json` is synthetic (seeded generator).

## Month 8 — Plugin SDK Hardening & Deterministic Replay
**Epic goal:** make the plugin layer production-grade.

### M8.1 — Plugin SDK documentation & contract tests
- **Deliverables:** `docs/plugin_sdk.md` — the contract, normalization schema, and how to add a new adapter; `tests/test_plugin_contract.py` — contract tests for every registered adapter.
- **Acceptance criteria:** every registered adapter passes the contract test; docs match the code.
- **Verification:** `pytest tests/test_plugin_contract.py` (offline).
- **Status:** [planned] — contract exists; docs and dedicated contract tests are not yet written.

### M8.2 — Deterministic replay & snapshot persistence
- **Deliverables:** `api/db.py` adapter_snapshots table; replay of a snapshot from the committed synthetic exports.
- **Acceptance criteria:** replaying the committed Jira/Linear exports produces identical normalized items (byte-identical JSON); snapshots are persisted and listed.
- **Verification:** `pytest tests/test_plugins.py -k replay` (offline); `scripts/verify_offline.sh` step 2.
- **Status:** [planned] — the table exists; replay tests are not yet written.

### M8.3 — Adapter error handling & graceful degradation
- **Deliverables:** adapters return structured errors (not exceptions) for missing/corrupt exports; API surfaces them.
- **Acceptance criteria:** a missing export returns `{error: ...}` with HTTP 200 (or 404 for unknown adapter); no unhandled exceptions.
- **Verification:** `pytest tests/test_plugins.py -k error` (offline); API test for a missing export.
- **Status:** [planned] — adapters already return structured errors; dedicated tests are not yet written.

## Month 9 — PWA Phase-Space UI (Desktop)
**Epic goal:** a responsive, mobile-first PWA for phase-space visualization.

### M9.1 — Vite + TypeScript PWA scaffold (offline)
- **Deliverables:** `web/` — Vite + TypeScript, service worker for offline caching, manifest, responsive layout.
- **Acceptance criteria:** `npm run build` succeeds offline; the app loads from a local static server with no network calls.
- **Verification:** `npm run build` (offline); Playwright desktop viewport test.
- **Status:** [planned] — the `web/` scaffold is not yet in place.

### M9.2 — Canvas phase-space rendering (trajectory + energy contours)
- **Deliverables:** `web/src/phaseSpace.ts` — Canvas rendering of the (q₁, q₂) trajectory and Hamiltonian energy contours.
- **Acceptance criteria:** the canvas renders a trajectory and at least one energy contour; rendering is deterministic for fixed inputs.
- **Verification:** Playwright desktop viewport test (`web/tests/phase-space.spec.ts`); `npm run build` (offline).
- **Status:** [planned].

### M9.3 — What-if scenario simulation (sliders)
- **Deliverables:** `web/src/whatIf.ts` — sliders for initial q/p and coupling constants; live re-simulation in the browser (Velocity Verlet, TypeScript).
- **Acceptance criteria:** moving a slider re-renders the trajectory within one frame; results match the Python reference within tolerance.
- **Verification:** Playwright desktop viewport test; `pytest tests/test_web.py` (offline, if a headless check is feasible).
- **Status:** [planned].

## Month 10 — PWA Mobile-First & Playwright Verification
**Epic goal:** a mobile-first PWA verified in real viewport emulation.

### M10.1 — Mobile-first responsive layout & touch interactions
- **Deliverables:** `web/src/styles.css` — mobile-first responsive layout; touch-friendly sliders and buttons.
- **Acceptance criteria:** the app is usable at 390×844 (iPhone) and 1280×800 (desktop); no horizontal scroll at mobile width.
- **Verification:** Playwright mobile viewport test (`web/tests/phase-space.spec.ts`, `mobile` project).
- **Status:** [planned].

### M10.2 — Playwright viewport emulation (desktop + mobile)
- **Deliverables:** `web/playwright.config.ts` — two projects (desktop 1280×800, mobile 390×844); tests for canvas rendering and slider interaction.
- **Acceptance criteria:** both projects pass offline against `vite preview`; tests run in < 60 s.
- **Verification:** `npx playwright test` (offline, with Chrome pre-installed).
- **Status:** [planned].

### M10.3 — Offline PWA (service worker + manifest)
- **Deliverables:** `web/public/sw.js` — cache-first service worker; `manifest.webmanifest` with icons and display mode.
- **Acceptance criteria:** the app loads offline after first visit (service worker caches the shell); manifest is valid.
- **Verification:** Playwright test with network disabled (`context.setOffline(true)`); `npm run build` (offline).
- **Status:** [planned].

## Month 11 — Enterprise Multi-Team Portfolio Coupling
**Epic goal:** coupled oscillators across dependent microservices/teams.

### M11.1 — Coupled-oscillator portfolio model (multi-team)
- **Deliverables:** `core/portfolio.py` — coupled Hamiltonian system across teams (coupling matrix between team metrics); `core/portfolio.py::couple_teams`.
- **Acceptance criteria:** 10 teams × 5 coordinates = 50 coupled coordinates over one quarter (260 steps) in < 50 ms on a single core; the coupled system conserves total energy; coupling matrix is PSD; per-team trajectories match independent simulations when couplings are zero.
- **Verification:** `pytest tests/test_portfolio.py` (offline).
- **Status:** [planned].

### M11.2 — Scenario branching & diffing engine
- **Deliverables:** `core/scenarios.py` — branch a trajectory at time t, diff two scenarios (energy drift, trajectory spread).
- **Acceptance criteria:** branching at t produces a valid trajectory from the branch point; diff metrics are finite and reported.
- **Verification:** `pytest tests/test_scenarios.py` (offline); API endpoint `/api/scenarios/diff` tested in `tests/test_api.py -k scenario`.
- **Status:** [planned].

### M11.3 — Burnout/instability early-warning detectors
- **Deliverables:** `core/early_warning.py` — detect burnout (energy drift, momentum decay) and instability (eigenvalue crossing) from a trajectory.
- **Acceptance criteria:** detectors fire on synthetic burnout scenarios and stay quiet on healthy trajectories; documented thresholds.
- **Verification:** `pytest tests/test_early_warning.py` (offline); API endpoint tested in `tests/test_api.py -k early_warning`.
- **Status:** [planned].

## Month 12 — Reproducible Executive Forecast Exports
**Epic goal:** reproducible, offline executive forecast exports.

### M12.1 — Executive forecast export (PDF/HTML)
- **Deliverables:** `api/exports.py` — reproducible HTML/PDF export of a forecast (trajectory, energy drift, early-warning status).
- **Acceptance criteria:** the export is byte-identical for fixed inputs (reproducible); it contains no external references.
- **Verification:** `pytest tests/test_exports.py` (offline); export generated and committed to `docs/forecast_example.html`.
- **Status:** [planned].

### M12.2 — Reproducible executive dashboard (offline)
- **Deliverables:** `web/` — a read-only executive dashboard (portfolio energy, early warnings, forecast) rendered from the API.
- **Acceptance criteria:** the dashboard renders offline; Playwright test passes in desktop and mobile viewports.
- **Verification:** `npx playwright test` (offline); `npm run build` (offline).
- **Status:** [planned].

### M12.3 — Final acceptance gate & documentation
- **Deliverables:** `docs/acceptance.md` — final acceptance checklist; README updated with the full 1-year status table.
- **Acceptance criteria:** every milestone in this roadmap is either [scaffold] or [done]; `scripts/verify_offline.sh` passes end-to-end offline.
- **Verification:** `scripts/verify_offline.sh` (offline); manual review of the acceptance checklist.
- **Status:** [planned] — this is the final milestone of the year.
