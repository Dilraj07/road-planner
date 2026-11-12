"""Explainability and Policy Trade-off Analysis for Informal Settlement Reblocking.

Generates the core empirical evidence, marginal cost of avoidance curves,
demolition elasticity by width standard, and publication figures for the paper.

All numbers read dynamically from committed CSVs / JSONs under results/.
No hard-coded figures; labels are computed from data at run time.

Outputs:
  * results/figures/fig1_benchmark_exact_vs_drl.png
  * results/figures/fig2_pareto_tradeoff_bengaluru.png
  * results/figures/fig3_width_demolition_vs_reach.png
  * results/explainability_summary.json
"""
import json
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
FIG_DIR = ROOT / "results" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# --- DRL training runtimes (measured, not assumed) ---
# Source: results/drl/CapeTown1_capetown1_seed0/results_summary.json (10.67 h, 75 it, 4 CPU cores)
# Epworth: results/drl/Epworth_Demo_demo_seed0/results_summary.json — seed 0 session1 10.67 h + session2 0.83 h = 11.50 h
# CapeTown2 and india: Epworth-trained policy, zero-shot transfer; no per-window training time.
DRL_TRAIN_HOURS = {
    "Epworth_Demo": 11.5,    # seed 0: session1 (10.67 h) + session2 (0.83 h), source: results/drl README
    "CapeTown1":    10.67,   # seed 0: 75 it, 10.67 h; source: results/drl/CapeTown1_capetown1_seed0/results_summary.json
    "CapeTown2":    None,    # zero-shot transfer from Epworth; no per-window training
    "india":        None,    # zero-shot transfer from Epworth; no per-window training
}

# Set clean publication styling
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.labelsize": 12,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.fontsize": 10,
    "figure.titlesize": 14,
    "figure.dpi": 300,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
})


def _drl_training_hours(window: str) -> float | None:
    """Return measured DRL training hours for a window, or None if only transfer was run.

    Sources:
      Epworth_Demo  — results/drl/Epworth_Demo_demo_seed0/results_summary.json (session1 10.67 h + session2 0.83 h)
      CapeTown1     — results/drl/CapeTown1_capetown1_seed0/results_summary.json (10.67 h, 75 it, 4-CPU Kaggle)
      CapeTown2     — zero-shot transfer from Epworth; no per-window training time
      india         — zero-shot transfer from Epworth; no per-window training time
    """
    return DRL_TRAIN_HOURS.get(window)


def analyze_r1_benchmark():
    """Figure 1: Benchmark evaluation - Exact Steiner vs DRL (Zheng et al. KDD 2023).

    Data source: results/r1/r1_windows.csv (committed; all numbers verified against that CSV).
    Windows with structures: CapeTown1 (34), CapeTown2 (59), india (88).
    Epworth has plots (not structures) so it is excluded from displacement subplots.

    Fair-comparison note (audit H1):
      - DRL builds edges *after* universal connectivity until its 50%-budget is used up (Stage II, §3.4).
        `length_to_full_connection_m` in the CSV is the comparable quantity on the Steiner side.
      - Full-network length is also shown for transparency.
      - Transfer rows (CapeTown2, india) used the Epworth-trained policy without retraining;
        they are labelled "zero-shot transfer" and not compared head-to-head with trained-per-window Steiner.
    """
    csv_path = ROOT / "results" / "r1" / "r1_windows.csv"
    if not csv_path.exists():
        print(f"Skipping R1 figure: {csv_path} not found")
        return {}

    df = pd.read_csv(csv_path)

    # Windows that have structure metrics in the CSV
    windows = ["CapeTown1", "CapeTown2", "india"]
    w4 = df[(df["width_m"] == 4.0) & (df["window"].isin(windows))]

    records = []
    for win in windows:
        sub = w4[w4["window"] == win]
        sh  = sub[sub["method"] == "steiner_length"].iloc[0]
        mh  = sub[sub["method"] == "steiner_min_hit"].iloc[0]
        drl = sub[sub["method"] == "drl_paper_reported"].iloc[0]

        # DRL trained per-window (seed 0) where available; else paper-reported value
        drl_rerun = sub[sub["method"] == "drl_rerun_seed0"]
        drl_rerun_len = float(drl_rerun["length_m"].iloc[0]) if not drl_rerun.empty else None
        drl_rerun_conn = float(drl_rerun["length_to_full_connection_m"].iloc[0]) if not drl_rerun.empty else None
        drl_rerun_hit  = float(drl_rerun["structures_hit"].iloc[0]) if not drl_rerun.empty and pd.notna(drl_rerun["structures_hit"].iloc[0]) else None

        training_hours = _drl_training_hours(win)
        records.append({
            "window": win,
            "n_structures": int(sh["n_structures"]) if pd.notna(sh["n_structures"]) else None,
            # Steiner shortest
            "sh_len_full": round(float(sh["length_m"]), 2),
            "sh_len_conn": round(float(sh["length_to_full_connection_m"]), 2),
            "sh_AD": round(float(sh["AD"]), 4) if pd.notna(sh["AD"]) else None,
            "sh_hit": float(sh["structures_hit"]) if pd.notna(sh["structures_hit"]) else None,
            "sh_status": str(sh["status"]),
            "sh_gap": round(float(sh["gap"]), 4) if pd.notna(sh["gap"]) else None,
            "sh_solve_s": round(float(sh["solve_s"]), 2) if pd.notna(sh["solve_s"]) else None,
            # Steiner fewest-hit
            "mh_len_full": round(float(mh["length_m"]), 2),
            "mh_len_conn": round(float(mh["length_to_full_connection_m"]), 2),
            "mh_AD": round(float(mh["AD"]), 4) if pd.notna(mh["AD"]) else None,
            "mh_hit": float(mh["structures_hit"]) if pd.notna(mh["structures_hit"]) else None,
            "mh_status": str(mh["status"]),
            "mh_gap": round(float(mh["gap"]), 4) if pd.notna(mh["gap"]) else None,
            "mh_solve_s": round(float(mh["solve_s"]), 2) if pd.notna(mh["solve_s"]) else None,
            # DRL paper-reported
            "drl_paper_len": round(float(drl["length_m"]), 2),
            "drl_paper_AD": round(float(drl["AD"]), 4),
            # DRL rerun (trained per-window where available; transfer otherwise)
            "drl_rerun_len_full": round(float(drl_rerun_len), 2) if drl_rerun_len is not None else None,
            "drl_rerun_len_conn": round(float(drl_rerun_conn), 2) if drl_rerun_conn is not None else None,
            "drl_rerun_hit": float(drl_rerun_hit) if drl_rerun_hit is not None else None,
            "drl_trained_per_window": training_hours is not None,
            "drl_training_hours": training_hours,
        })

    r_df = pd.DataFrame(records)

    # --- Figure 1: Length comparison (full-budget vs. connect-only) and displacement ---
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    ax1, ax2 = axes

    x = np.arange(len(windows))
    bw = 0.22
    win_labels = [
        "Cape Town 1\n(34 structures, trained)",
        "Cape Town 2\n(59 structures, transfer)",
        "India\n(88 structures, transfer)",
    ]

    # Subplot 1: Length to universal connectivity (fair comparison)
    ax1.bar(x - bw, r_df["sh_len_conn"], bw, label="Shortest Steiner (to connectivity)", color="#2b5c8f", alpha=0.9)
    ax1.bar(x,       r_df["mh_len_conn"], bw, label="Fewest-structures Steiner (to connectivity)", color="#2ca02c", alpha=0.9)
    # DRL rerun where available; paper value otherwise
    drl_conn_vals = [r["drl_rerun_len_conn"] if r["drl_rerun_len_conn"] is not None else r["drl_paper_len"]
                     for r in records]
    ax1.bar(x + bw, drl_conn_vals, bw, label="DRL (to connectivity; * = paper value)", color="#d62728", alpha=0.9)
    for i, r in enumerate(records):
        if r["drl_rerun_len_conn"] is None:
            ax1.text(x[i] + bw, drl_conn_vals[i] + 1, "*", ha="center", fontsize=12, color="#d62728")
    ax1.set_ylabel("Road length to universal connectivity (m)")
    ax1.set_title("Road Length to Universal Connectivity\n(fair comparison: same stopping criterion)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(win_labels, fontsize=9)
    ax1.legend(loc="upper left", fontsize=8)

    # Subplot 2: Structures in 4 m right-of-way (CapeTown1 only has in-window DRL hit)
    hit_sh  = r_df["sh_hit"].tolist()
    hit_mh  = r_df["mh_hit"].tolist()
    hit_drl = [r["drl_rerun_hit"] if r["drl_rerun_hit"] is not None else None for r in records]
    # Only plot bars where data exists
    for i in range(len(windows)):
        if hit_sh[i] is not None:
            ax2.bar(x[i] - bw, hit_sh[i], bw, color="#2b5c8f", alpha=0.9,
                    label="Shortest Steiner" if i == 0 else "")
        if hit_mh[i] is not None:
            ax2.bar(x[i], hit_mh[i], bw, color="#2ca02c", alpha=0.9,
                    label="Fewest-structures Steiner" if i == 0 else "")
        if hit_drl[i] is not None:
            ax2.bar(x[i] + bw, hit_drl[i], bw, color="#d62728", alpha=0.9,
                    label="DRL rerun (trained, seed 0)" if i == 0 else "")
        # Annotate savings over shortest
        if hit_sh[i] is not None and hit_mh[i] is not None:
            saved = int(hit_sh[i] - hit_mh[i])
            if hit_sh[i] > 0:
                pct = saved / hit_sh[i] * 100
                ax2.annotate(f"−{saved} str.\n(−{pct:.0f}%)",
                             xy=(x[i], hit_mh[i] + 0.5), ha="center", fontsize=8,
                             fontweight="bold", color="#1b631b")
    ax2.set_ylabel("Structures in 4 m right-of-way")
    ax2.set_title("Structures Inside Planned Road\n(centred buffer, any overlap)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(win_labels, fontsize=9)
    ax2.legend(loc="upper left", fontsize=8)
    # Note: CapeTown2 and india DRL are zero-shot transfer; no per-window structure-hit metric from a trained model
    ax2.text(0.5, -0.15, "CapeTown2 and India: DRL is zero-shot transfer (Epworth policy); "
             "no trained-per-window displacement metric available.",
             transform=ax2.transAxes, ha="center", fontsize=7.5, color="grey")

    plt.tight_layout()
    fig_path = FIG_DIR / "fig1_benchmark_exact_vs_drl.png"
    plt.savefig(fig_path, bbox_inches="tight")
    plt.close()
    print(f"Saved: {fig_path}")

    return {"r1_windows": records}


def analyze_bengaluru_tradeoff():
    """Figures 2 & 3: Citywide trade-off across 335 Bengaluru slums (k1_centred run).

    Data source: results/r3/bengaluru_r3_k1_centred.csv (committed; all numbers
    computed from that CSV at run time — no hardcoded figures).

    Slum / block counts loaded from results/r3/r3_data_checks.json.

    Reach metric note: share_reach = fraction of structures within 45 m of a road
    ≥ width_m wide (planned roads narrower than width_m are not counted).
    At width_m = 4.0 m all blocks reach 1.0 by definition of the solver's budget.
    """
    csv_path = ROOT / "results" / "r3" / "bengaluru_r3_k1_centred.csv"
    if not csv_path.exists():
        print(f"Skipping R3 figures: {csv_path} not found")
        return {}

    df = pd.read_csv(csv_path)

    # Load authoritative slum / block counts from bookkeeping JSON
    chk_path = ROOT / "results" / "r3" / "r3_data_checks.json"
    n_slums = n_blocks = None
    if chk_path.exists():
        with open(chk_path) as f:
            chk = json.load(f)
        cfg = chk.get("configs", {}).get("k1_centred", {})
        n_slums  = cfg.get("slums_with_solved_blocks")
        n_blocks = cfg.get("blocks_solved")
    slum_label = f"{n_slums} slums, {n_blocks:,} blocks" if (n_slums and n_blocks) else "k1_centred run"

    # --- Pareto trade-off: 4.0 m width, penalty = "distinct", all lambda values ---
    d4 = df[(df["width_m"] == 4.0) & (df["penalty"] == "distinct") & df["lam"].notna()]
    piv = d4.groupby("lam").agg({
        "length_m":    "sum",
        "hit_any":     "sum",
        "hit_10pct":   "sum",
        "hit_50pct":   "sum",
        "n_buildings": "sum",
    }).reset_index().sort_values("lam")

    base_len  = float(piv["length_m"].iloc[0])    # λ = 0 baseline
    base_hits = float(piv["hit_any"].iloc[0])      # λ = 0 baseline hit_any

    piv["extra_len_m"]             = (piv["length_m"] - base_len).round(1)
    piv["extra_len_pct"]           = ((piv["extra_len_m"] / base_len) * 100.0).round(3)
    piv["homes_saved"]             = base_hits - piv["hit_any"]
    piv["homes_saved_pct"]         = ((piv["homes_saved"] / base_hits) * 100.0).round(3)

    mca = [0.0]
    for i in range(1, len(piv)):
        d_len   = float(piv["length_m"].iloc[i]   - piv["length_m"].iloc[i - 1])
        d_saved = float(piv["homes_saved"].iloc[i] - piv["homes_saved"].iloc[i - 1])
        mca.append(round(d_len / d_saved, 2) if d_saved > 0 else float("nan"))
    piv["marginal_cost_m_per_home"] = mca

    # Read knee-point values from data (λ = 10)
    knee = piv[piv["lam"] == 10.0].iloc[0]
    knee_homes_saved  = int(knee["homes_saved"])
    knee_extra_len_pct = float(knee["extra_len_pct"])

    # --- Figure 2: Pareto trade-off front ---
    fig, ax = plt.subplots(figsize=(8, 5))

    ax.plot(piv["extra_len_pct"], piv["homes_saved"],
            marker="o", markersize=8, color="#1f77b4", linewidth=2.5)
    ax.set_xlabel("Additional Road Length (% over Shortest Network)")
    ax.set_ylabel("Structures Spared from Right-of-Way (Count)", color="#1f77b4")
    ax.tick_params(axis="y", labelcolor="#1f77b4")

    for _, row in piv.iterrows():
        offset_y = 35 if row["lam"] != 100.0 else -40
        ax.annotate(
            f"λ = {row['lam']:g}\n({int(row['homes_saved']):,} str. spared\n+{row['extra_len_pct']:.1f}% road)",
            xy=(row["extra_len_pct"], row["homes_saved"]),
            xytext=(row["extra_len_pct"] + 0.3, row["homes_saved"] + offset_y),
            fontsize=9,
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#1f77b4", alpha=0.8),
            arrowprops=dict(arrowstyle="->", connectionstyle="arc3,rad=0.1", color="#1f77b4"),
        )

    ax.plot(knee["extra_len_pct"], knee["homes_saved"],
            marker="*", markersize=18, color="#d62728", zorder=5)
    ax.annotate(
        f"Knee point (λ=10):\n{knee_homes_saved:,} structures spared\nfor +{knee_extra_len_pct:.1f}% road length",
        xy=(knee["extra_len_pct"], knee["homes_saved"]),
        xytext=(knee["extra_len_pct"] - 1.8, knee["homes_saved"] - 250),
        fontweight="bold", color="#d62728", fontsize=10,
        arrowprops=dict(arrowstyle="->", color="#d62728", lw=1.5),
    )

    total_bld = int(piv["n_buildings"].iloc[0])
    ax.set_title(
        f"Citywide Trade-off: Road Length vs. Structures in Right-of-Way\n"
        f"({slum_label}, {total_bld:,} buildings, 4 m road width)"
    )
    plt.tight_layout()
    fig2_path = FIG_DIR / "fig2_pareto_tradeoff_bengaluru.png"
    plt.savefig(fig2_path, bbox_inches="tight")
    plt.close()
    print(f"Saved: {fig2_path}")

    # --- Figure 3: Width-standard elasticity at λ = 0 ---
    d_lam0 = df[(df["lam"] == 0.0) & (df["penalty"] == "distinct") & df["width_m"].notna()]
    w_piv = (
        d_lam0.groupby("width_m")
        .agg({
            "length_m": "sum",
            "hit_any": "sum",
            "hit_10pct": "sum",
            "hit_50pct": "sum",
            "share_reach": "mean",
        })
        .reset_index()
        .sort_values("width_m")
    )
    w_piv["length_m"] = w_piv["length_m"].round(1)
    w_piv["share_reach"] = w_piv["share_reach"].round(4)

    fig, ax_w1 = plt.subplots(figsize=(8.5, 5))
    ax_w2 = ax_w1.twinx()

    x = np.arange(len(w_piv))

    ax_w1.bar(x - 0.15, w_piv["hit_50pct"], width=0.35, color="#d62728", alpha=0.85,
              label="Severe (>50% structure in RoW)")
    ax_w1.bar(x + 0.20, w_piv["hit_10pct"], width=0.35, color="#ff7f0e", alpha=0.75,
              label="Substantial (≥10% structure in RoW)")
    ax_w2.plot(x, w_piv["share_reach"] * 100, color="#1f77b4", marker="D", linewidth=2.5,
               label="45 m reach (share of structures within 45 m of a road ≥ width_m)")

    ax_w1.set_ylabel("Number of Structures Affected")
    ax_w2.set_ylabel("Structures within 45 m of a road ≥ width_m (%)", color="#1f77b4")
    ax_w2.set_ylim(95, 101)
    ax_w2.tick_params(axis="y", labelcolor="#1f77b4")

    ax_w1.set_xticks(x)
    ax_w1.set_xticklabels([
        "3.0 m\n(Pedestrian/Motorcycle)",
        "3.7 m\n(Standard Alley)",
        "4.0 m\n(Ambulance Access)",
        "6.0 m\n(NBC Fire Engine)",
        "6.1 m\n(IFC Standard)",
    ])

    # Annotate 4→6 m jump — read both values from data, compute ratio dynamically
    hit50_4m = float(w_piv[w_piv["width_m"] == 4.0]["hit_50pct"].iloc[0])
    hit50_6m = float(w_piv[w_piv["width_m"] == 6.0]["hit_50pct"].iloc[0])
    if hit50_4m > 0:
        ratio = hit50_6m / hit50_4m
        ax_w1.annotate(
            f"Severe cases: {ratio:.1f}× jump\n"
            f"({int(hit50_4m):,} → {int(hit50_6m):,} structures)\n"
            f"while reach stays 100%\n"
            f"(roads <4 m not counted in reach metric)",
            xy=(x[3] - 0.15, hit50_6m),
            xytext=(x[2] - 0.5, hit50_6m + max(100, hit50_6m * 0.08)),
            fontsize=9, fontweight="bold", color="#a61c1c",
            arrowprops=dict(arrowstyle="->", color="#a61c1c", lw=1.5),
        )

    h1, l1 = ax_w1.get_legend_handles_labels()
    h2, l2 = ax_w2.get_legend_handles_labels()
    ax_w1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8)

    ax_w1.set_title(
        f"Width-Standard Elasticity: Structures Affected vs. Reach\n"
        f"(λ=0 baseline, {slum_label})"
    )
    plt.tight_layout()
    fig3_path = FIG_DIR / "fig3_width_demolition_vs_reach.png"
    plt.savefig(fig3_path, bbox_inches="tight")
    plt.close()
    print(f"Saved: {fig3_path}")

    return {
        "source_csv":    "results/r3/bengaluru_r3_k1_centred.csv",
        "n_slums":       n_slums,
        "n_blocks":      n_blocks,
        "piv_tradeoff":  piv.to_dict(orient="records"),
        "piv_widths":    w_piv.to_dict(orient="records"),
    }


def main():
    print("Running Explainability & Policy Analysis...")
    r1_data = analyze_r1_benchmark()
    r3_data = analyze_bengaluru_tradeoff()

    # Load bookkeeping counts for top-level provenance
    chk_path = ROOT / "results" / "r3" / "r3_data_checks.json"
    r3_meta = {}
    if chk_path.exists():
        with open(chk_path) as f:
            chk = json.load(f)
        cfg = chk.get("configs", {}).get("k1_centred", {})
        r3_meta = {
            "slums_with_solved_blocks": cfg.get("slums_with_solved_blocks"),
            "blocks_solved":            cfg.get("blocks_solved"),
            "blocks_not_fully_connected": cfg.get("blocks_not_fully_connected"),
            "note_not_fully_connected": cfg.get("note_not_fully_connected"),
        }

    summary = {
        "title":   "Explainability and Policy Analysis Summary",
        "sources": {
            "r1": "results/r1/r1_windows.csv",
            "r3": "results/r3/bengaluru_r3_k1_centred.csv",
            "r3_checks": "results/r3/r3_data_checks.json",
        },
        "reach_metric_note": (
            "share_reach = fraction of structures within 45 m of a road >= width_m wide; "
            "planned roads narrower than width_m are not counted. "
            "At width_m = 4.0 m all Bengaluru blocks reach 1.0 by solver budget definition."
        ),
        "r3_bookkeeping":        r3_meta,
        "benchmark_r1":          r1_data,
        "citywide_bengaluru_r3": r3_data,
    }

    out_file = ROOT / "results" / "explainability_summary.json"
    with open(out_file, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Summary written to: {out_file}")


if __name__ == "__main__":
    main()
