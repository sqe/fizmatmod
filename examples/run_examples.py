#!/usr/bin/env python3
"""Reproduce the FizMatMod paper figures headlessly (no GUI required).

Usage: python3 examples/run_examples.py [--out plots]
Saves PNG figures to the output directory using the Agg backend.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")  # headless: never open a GUI window
import matplotlib.pyplot as plt
import numpy as np

from core.model import platform_model, HamiltonianSystem
from core.integrators import integrate

Q0 = np.array([50.0, 100.0, 2.0, 80.0, 5.0])
P_POS = np.array([7.0, -5.0, -0.2, 8.0, 0.0])
P_NEG = np.array([5.0, 20.0, 0.5, 10.0, 1.0])
Q_NEG = np.array([50.0, 200.0, 5.0, 100.0, 10.0])


def _trajectory_plot(ax, t, Q, title):
    sc = ax.scatter(Q[:, 0], Q[:, 1], c=t, cmap="plasma")
    ax.plot(Q[:, 0], Q[:, 1], color="gray", linestyle="--", alpha=0.5)
    ax.set_title(title)
    ax.set_xlabel("Cumulative Deployments ($q_1$)")
    ax.set_ylabel("Cumulative Toil ($q_2$)")
    ax.grid(True)
    plt.colorbar(sc, ax=ax, label="Time (weeks)")


def _metrics_plot(ax, t, Q, title):
    for i, name in enumerate(["Deployments ($q_1$)", "Toil ($q_2$)", "Incidents ($q_3$)", "Resource Price ($q_4$)", "Downtime ($q_5$)"]):
        ax.plot(t, Q[:, i], label=name)
    ax.set_title(title)
    ax.set_xlabel("Time (weeks)")
    ax.set_ylabel("Cumulative Value")
    ax.grid(True)
    ax.legend()


def main():
    ap = argparse.ArgumentParser(description="Reproduce FizMatMod paper figures headlessly.")
    ap.add_argument("--out", type=Path, default=Path("plots"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    sys = platform_model()
    t, Qpos, Ppos = integrate(sys, Q0, P_POS, (0.0, 5.0), 0.05, method="ruth_forest")
    t2, Qneg, _ = integrate(sys, Q_NEG, P_NEG, (0.0, 5.0), 0.05, method="ruth_forest")

    # Positive outcome (Example 8).
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(18, 6))
    _trajectory_plot(ax1, t, Qpos, "Positive Outcome: Trajectory in (Deployments, Toil) Space")
    _metrics_plot(ax2, t, Qpos, "Positive Outcome: Metrics vs. Time")
    fig.tight_layout()
    fig.savefig(args.out / "eight_example_positive_outcome.png", dpi=150)
    plt.close(fig)

    # Negative outcome (Example 7).
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(18, 6))
    _trajectory_plot(ax1, t2, Qneg, "Negative Outcome: Trajectory in (Deployments, Toil) Space")
    _metrics_plot(ax2, t2, Qneg, "Negative Outcome: Metrics vs. Time")
    fig.tight_layout()
    fig.savefig(args.out / "seven_example.png", dpi=150)
    plt.close(fig)

    # Lagrangian / energy plot (positive outcome).
    kinetic = np.array([sys.kinetic(Ppos[i]) for i in range(len(t))])
    potential = np.array([sys.potential(Qpos[i]) for i in range(len(t))])
    lagrangian = kinetic - potential
    fig, ax = plt.subplots(figsize=(12, 8))
    ax.plot(t, kinetic, label="Kinetic Energy ($T$)")
    ax.plot(t, potential, label="Potential Energy ($V$)")
    ax.plot(t, lagrangian, label="Lagrangian ($L = T - V$)")
    ax.set_title("Energy and Lagrangian over Time (Positive Outcome)")
    ax.set_xlabel("Time (weeks)")
    ax.set_ylabel("Value")
    ax.grid(True)
    ax.legend()
    fig.tight_layout()
    fig.savefig(args.out / "Figure_8b.png", dpi=150)
    plt.close(fig)

    # Features vs bugs (2-variable model from the paper's Example 4).
    sys2 = HamiltonianSystem(masses=np.array([1.0, 1.5]), stiffness_diag=np.array([1.0, 2.0]), couplings={(0, 1): 0.5})
    t3, Q2, _ = integrate(sys2, np.array([5.0, 2.0]), np.array([1.0, 0.75]), (0.0, 10.0), 0.05, method="ruth_forest")
    fig, ax = plt.subplots(figsize=(10, 6))
    sc = ax.scatter(Q2[:, 0], Q2[:, 1], c=t3, cmap="viridis")
    ax.plot(Q2[:, 0], Q2[:, 1], color="gray", linestyle="--", alpha=0.5)
    ax.set_title("Trajectory in (Features, Bugs) Space")
    ax.set_xlabel("Number of Features ($q_1$)")
    ax.set_ylabel("Number of Bugs ($q_2$)")
    ax.grid(True)
    plt.colorbar(sc, ax=ax, label="Time (weeks)")
    fig.tight_layout()
    fig.savefig(args.out / "first_example.png", dpi=150)
    plt.close(fig)

    print(f"Saved figures to {args.out}/")


if __name__ == "__main__":
    main()
