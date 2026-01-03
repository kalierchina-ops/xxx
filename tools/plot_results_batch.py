"""
Batch plot generator for v45 monitor points.

This script searches recursively for 'monitor_points.csv' under a results directory,
then generates 'analysis_plots.png' beside each CSV.

Expected columns (v45):
- step
- P_kN
- delta_mm
- M_P0R_kNm
- M_P1R_kNm
- M_SR_kNm
- Beta_P1R
"""
from __future__ import annotations

import os
import glob
import pandas as pd
import matplotlib.pyplot as plt


def plot_one_monitor_csv(csv_path: str, out_png: str) -> None:
    df = pd.read_csv(csv_path)
    if df is None or df.empty:
        return

    # Create one figure with 3 panels (Load-Deflection, Moments, Beta)
    fig = plt.figure(figsize=(10, 12), dpi=150)

    ax1 = fig.add_subplot(3, 1, 1)
    if "delta_mm" in df.columns and "P_kN" in df.columns:
        ax1.plot(df["delta_mm"], df["P_kN"])
        ax1.set_xlabel("Deflection (mm)")
        ax1.set_ylabel("Load (kN)")
        ax1.set_title("Load vs Deflection")
        ax1.grid(True, alpha=0.3)
    else:
        ax1.text(0.5, 0.5, "Missing: delta_mm / P_kN", ha="center", va="center")

    ax2 = fig.add_subplot(3, 1, 2)
    if "P_kN" in df.columns:
        for col, lab in [("M_P0R_kNm", "P0 (Support)"), ("M_P1R_kNm", "P1R (End-Plate)"), ("M_SR_kNm", "SR (Midspan)")]:
            if col in df.columns:
                ax2.plot(df["P_kN"], df[col], label=lab)
        ax2.set_xlabel("Load (kN)")
        ax2.set_ylabel("Moment (kN·m)")
        ax2.set_title("Moments at P0/P1/S")
        ax2.grid(True, alpha=0.3)
        ax2.legend(loc="best")
    else:
        ax2.text(0.5, 0.5, "Missing: P_kN", ha="center", va="center")

    ax3 = fig.add_subplot(3, 1, 3)
    if "P_kN" in df.columns and "Beta_P1R" in df.columns:
        ax3.plot(df["P_kN"], df["Beta_P1R"])
        ax3.axhline(1.0, linestyle=":", linewidth=1.0)
        ax3.set_xlabel("Load (kN)")
        ax3.set_ylabel("Beta = M_FE / M_elastic")
        ax3.set_title("Redistribution Factor β at P1R")
        ymax = float(df["Beta_P1R"].max()) if len(df["Beta_P1R"]) else 1.5
        ax3.set_ylim(0.0, max(1.5, ymax * 1.05))
        ax3.grid(True, alpha=0.3)
    else:
        ax3.text(0.5, 0.5, "Missing: P_kN / Beta_P1R", ha="center", va="center")

    fig.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, bbox_inches="tight")
    plt.close(fig)


def plot_all_results(results_base_dir: str = "results_doe", quiet: bool = False) -> int:
    """
    Returns number of samples processed.
    """
    csv_files = glob.glob(os.path.join(results_base_dir, "**", "monitor_points.csv"), recursive=True)
    n = 0
    for csv_path in csv_files:
        sample_dir = os.path.dirname(csv_path)
        out_png = os.path.join(sample_dir, "analysis_plots.png")
        try:
            plot_one_monitor_csv(csv_path, out_png)
            n += 1
            if not quiet:
                print(f"[OK] {out_png}")
        except Exception as e:
            if not quiet:
                print(f"[FAIL] {csv_path}: {e}")
    return n


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results_doe", help="Base directory containing sample folders")
    args = ap.parse_args()
    n = plot_all_results(args.results, quiet=False)
    print(f"Done. Plotted {n} sample(s).")
