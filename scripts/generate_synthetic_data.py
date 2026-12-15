#!/usr/bin/env python3
"""Deterministic synthetic dataset generator for FizMatMod.

Generates 12 months of simulated multi-team software engineering telemetry plus
mock export schemas (Jira, Linear, Git commit logs). Everything is 100% synthetic
and fully deterministic: the same seed always produces byte-identical output.

Usage:
    python3 scripts/generate_synthetic_data.py [--seed 42] [--out data/synthetic]
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

TEAMS = ["platform", "api-gateway", "web-frontend", "data-pipeline"]
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]
SEED = 42

# Synthetic team-level baselines (deterministic, no real data).
BASELINES = {
    "platform":      {"features_per_month": 14, "bugs_per_month": 6, "toil_hours_per_month": 120, "incidents_per_month": 2.0},
    "api-gateway":   {"features_per_month": 11, "bugs_per_month": 5, "toil_hours_per_month": 95,  "incidents_per_month": 1.6},
    "web-frontend":  {"features_per_month": 18, "bugs_per_month": 8, "toil_hours_per_month": 140, "incidents_per_month": 2.4},
    "data-pipeline": {"features_per_month": 9,  "bugs_per_month": 4, "toil_hours_per_month": 80,  "incidents_per_month": 1.2},
}
# A production incident shockwave in month index 6 (July) and a capacity shift in month 9.
SHOCKWAVE_MONTH = 6   # 0-based index -> July
CAPACITY_SHIFT_MONTH = 8  # 0-based index -> September


def _rng(seed):
    return np.random.default_rng(seed)


def generate(seed=SEED, out_dir=Path("data/synthetic")):
    rng = _rng(seed)
    out_dir = Path(out_dir)
    (out_dir / "exports").mkdir(parents=True, exist_ok=True)

    # ---------------- monthly telemetry (per team per month) ----------------
    features, bugs, toil, incidents, capacity = [], [], [], [], []
    for ti, team in enumerate(TEAMS):
        base = BASELINES[team]
        for mi, month in enumerate(MONTHS):
            shock = 1.0 + (2.6 if mi == SHOCKWAVE_MONTH else 0.0)
            # Feature deliveries: trend + noise, dip during shockwave month.
            f = max(0, int(round(base["features_per_month"] * (1.0 + 0.03 * mi) * shock * rng.uniform(0.85, 1.15))))
            # Bug backlog: grows with features, reduced by fixes; shockwave spikes it.
            b = max(0, int(round(base["bugs_per_month"] * (1.0 + 0.05 * mi) * shock * rng.uniform(0.8, 1.2))))
            # Toil hours: baseline + shockwave spike.
            t = max(0, int(round(base["toil_hours_per_month"] * (1.0 + 0.02 * mi) * shock * rng.uniform(0.85, 1.15))))
            # Incidents: baseline + shockwave spike (shockwave magnitude recorded).
            inc = max(0, int(round(base["incidents_per_month"] * (1.0 + 0.04 * mi) * shock * rng.uniform(0.7, 1.3))))
            shockwave = float(shock - 1.0) if mi == SHOCKWAVE_MONTH else 0.0
            # Sprint capacity: planned vs actual; shift in month CAPACITY_SHIFT_MONTH.
            planned = int(round(base["features_per_month"] * 1.2))
            actual = int(round(planned * (0.55 if mi == CAPACITY_SHIFT_MONTH else rng.uniform(0.85, 1.05))))
            features.append({"month": month, "team": team, "features_delivered": f})
            bugs.append({"month": month, "team": team, "bug_backlog": b})
            toil.append({"month": month, "team": team, "toil_hours": t})
            incidents.append({"month": month, "team": team, "incidents": inc, "shockwave_magnitude": round(shockwave, 3)})
            capacity.append({"month": month, "team": team, "planned_capacity": planned, "actual_capacity": actual})

    # ---------------- mock exports (Jira / Linear / Git) ----------------
    jira_issues, linear_issues, git_commits = [], [], []
    for ti, team in enumerate(TEAMS):
        prefix = {"platform": "PLAT", "api-gateway": "APIGW", "web-frontend": "WEBFE", "data-pipeline": "DATAP"}[team]
        for mi, month in enumerate(MONTHS):
            n_issues = int(rng.integers(2, 6))
            for k in range(n_issues):
                key = f"{prefix}-{1000 + mi * 10 + k}"
                title = f"{team.replace('-', ' ').title()} task {mi + 1}.{k + 1}"
                status = ["To Do", "In Progress", "Done"][int(rng.integers(0, 3))]
                priority = ["Low", "Medium", "High"][int(rng.integers(0, 3))]
                created = f"{month}-{int(rng.integers(1, 28)):02d}T09:00:00Z"
                jira_issues.append({"key": key, "summary": title, "status": status, "priority": priority, "team": team, "created_at": created})
                linear_issues.append({"id": f"lin-{team}-{mi + 1}-{k + 1}", "name": title, "state": status.lower().replace(" ", "_"), "priority": priority.lower(), "team": team, "created_at": created})
            # 2-4 synthetic commits per month per team.
            for k in range(int(rng.integers(2, 5))):
                git_commits.append({
                    "hash": rng.bytes(20).hex(),
                    "author_name": f"Synthetic Author {ti + 1}.{k + 1}",
                    "author_email": f"synthetic-{ti + 1}.{k + 1}@example.invalid",
                    "date": f"{month}-{int(rng.integers(1, 28)):02d}T12:00:00Z",
                    "message": f"{team}: synthetic commit {mi + 1}.{k + 1}",
                    "team": team,
                })

    # ---------------- write outputs (deterministic ordering) ----------------
    def _write_csv(path, rows, fieldnames):
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fieldnames)
            w.writeheader()
            for r in rows:
                w.writerow(r)

    def _write_json(path, obj):
        path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")

    _write_csv(out_dir / "features_deliveries.csv", features, ["month", "team", "features_delivered"])
    _write_csv(out_dir / "bug_backlog.csv", bugs, ["month", "team", "bug_backlog"])
    _write_csv(out_dir / "toil_hours.csv", toil, ["month", "team", "toil_hours"])
    _write_csv(out_dir / "incidents.csv", incidents, ["month", "team", "incidents", "shockwave_magnitude"])
    _write_csv(out_dir / "sprint_capacity.csv", capacity, ["month", "team", "planned_capacity", "actual_capacity"])
    _write_json(out_dir / "features_deliveries.json", {"seed": seed, "teams": TEAMS, "months": MONTHS, "rows": features})
    _write_json(out_dir / "bug_backlog.json", {"seed": seed, "teams": TEAMS, "months": MONTHS, "rows": bugs})
    _write_json(out_dir / "toil_hours.json", {"seed": seed, "teams": TEAMS, "months": MONTHS, "rows": toil})
    _write_json(out_dir / "incidents.json", {"seed": seed, "teams": TEAMS, "months": MONTHS, "rows": incidents})
    _write_json(out_dir / "sprint_capacity.json", {"seed": seed, "teams": TEAMS, "months": MONTHS, "rows": capacity})
    _write_json(out_dir / "exports" / "jira_export.json", {"seed": seed, "issues": jira_issues})
    _write_json(out_dir / "exports" / "linear_export.json", {"seed": seed, "issues": linear_issues})
    _write_json(out_dir / "exports" / "git_log.json", {"seed": seed, "commits": git_commits})
    return {"features": len(features), "bugs": len(bugs), "toil": len(toil), "incidents": len(incidents), "capacity": len(capacity), "jira_issues": len(jira_issues), "linear_issues": len(linear_issues), "git_commits": len(git_commits)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate deterministic synthetic datasets for FizMatMod.")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", type=Path, default=Path("data/synthetic"))
    args = ap.parse_args()
    stats = generate(seed=args.seed, out_dir=args.out)
    print(f"Generated synthetic dataset in {args.out}: {stats}")
