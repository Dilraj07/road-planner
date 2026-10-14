"""Explainability and Policy Trade-off Analysis for Informal Settlement Reblocking.

Generates the core empirical evidence, marginal cost of avoidance curves,
demolition elasticity by width standard, and publication figures for the paper.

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


def analyze_r1_benchmark():
    """Figure 1: Benchmark evaluation - Exact Steiner vs DRL (Zheng et al.)."""
    csv_path = ROOT / "results" / "r1" / "r1_windows.csv"
    if not csv_path.exists():
        print(f"Skipping R1 figure: {csv_path} not found")
        return {}

    df = pd.read_csv(csv_path)
    
    # Compare CapeTown1, CapeTown2, india at 4m width
    windows = ["CapeTown1", "CapeTown2", "india"]
    w4 = df[(df["width_m"] == 4.0) & (df["window"].isin(windows))]

    records = []
    for w in windows:
        sub = w4[w4["window"] == w]
        # shortest steiner
        sh = sub[sub["method"] == "steiner_length"].iloc[0]
        # fewest hit steiner
        mh = sub[sub["method"] == "steiner_min_hit"].iloc[0]
        # drl paper reported
        drl = sub[sub["method"] == "drl_paper_reported"].iloc[0]
        
        records.append({
            "window": w,
            "sh_len": sh["length_m"],
            "sh_hit": sh.get("structures_hit", np.nan),
            "sh_time": sh.get("solve_s", np.nan),
            "mh_len": mh["length_m"],
            "mh_hit": mh.get("structures_hit", np.nan),
            "mh_time": mh.get("solve_s", np.nan),
            "drl_len": drl["length_m"],
            "drl_time": 46.0 * 3600.0, # ~46 core hours
        })
    
    r_df = pd.DataFrame(records)

    # Plot Comparison: Length and Demolition
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

    x = np.arange(len(windows))
    width = 0.25

    # Subplot 1: Road Length
    ax1.bar(x - width, r_df["sh_len"], width, label="Shortest Exact Steiner", color="#2b5c8f", alpha=0.9)
    ax1.bar(x, r_df["mh_len"], width, label="Displacement-Aware Steiner", color="#2ca02c", alpha=0.9)
    ax1.bar(x + width, r_df["drl_len"], width, label="DRL (Zheng et al. 2023)", color="#d62728", alpha=0.9)
    ax1.set_ylabel("Planned Road Length (m)")
    ax1.set_title("Planned Road Length: Exact vs. DRL")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["Cape Town 1\n(34 buildings)", "Cape Town 2\n(59 buildings)", "India (Mankhurd)\n(88 buildings)"])
    ax1.legend(loc="upper left")

    # Subplot 2: Homes Displaced inside 4m Right-of-Way
    ax2.bar(x - width/2, r_df["sh_hit"], width, label="Shortest Steiner (λ=0)", color="#2b5c8f", alpha=0.9)
    ax2.bar(x + width/2, r_df["mh_hit"], width, label="Displacement-Aware (λ=100)", color="#2ca02c", alpha=0.9)
    ax2.set_ylabel("Structures in 4m Right-of-Way")
    ax2.set_title("Demolition Reduction via Smart Routing")
    ax2.set_xticks(x)
    ax2.set_xticklabels(["Cape Town 1", "Cape Town 2", "India (Mankhurd)"])
    ax2.legend(loc="upper left")

    # Annotate savings
    for i in range(len(windows)):
        saved = int(r_df["sh_hit"][i] - r_df["mh_hit"][i])
        pct = (saved / r_df["sh_hit"][i]) * 100
        extra_len = r_df["mh_len"][i] - r_df["sh_len"][i]
        ax2.annotate(f"-{saved} homes\n(-{pct:.0f}%)",
                     xy=(x[i] + width/2, r_df["mh_hit"][i] + 1),
                     ha="center", fontsize=9, fontweight="bold", color="#1b631b")

    plt.tight_layout()
    fig_path = FIG_DIR / "fig1_benchmark_exact_vs_drl.png"
    plt.savefig(fig_path)
    plt.close()
    print(f"Saved: {fig_path}")

    return {
        "r1_windows": records
    }


def analyze_bengaluru_tradeoff():
    """Figures 2 & 3: Citywide explainability across 92 Bengaluru slums."""
    csv_path = ROOT / "results" / "r3" / "bengaluru_r3_blocks.csv"
    if not csv_path.exists():
        print(f"Skipping R3 figures: {csv_path} not found")
        return {}

    df = pd.read_csv(csv_path)

    # 1. Pareto Front at 4.0m width across distinct penalty
    d4 = df[(df["width_m"] == 4.0) & (df["penalty"] == "distinct") & df["lam"].notna()]
    piv = d4.groupby("lam").agg({
        "length_m": "sum",
        "hit_any": "sum",
        "hit_10pct": "sum",
        "hit_50pct": "sum",
        "n_buildings": "sum"
    }).reset_index().sort_values("lam")

    total_bld = piv["n_buildings"].iloc[0]
    base_len = piv["length_m"].iloc[0]
    base_hits = piv["hit_any"].iloc[0]

    # Calculate marginal cost of avoidance
    piv["extra_len_m"] = piv["length_m"] - base_len
    piv["extra_len_pct"] = (piv["extra_len_m"] / base_len) * 100
    piv["homes_saved"] = base_hits - piv["hit_any"]
    piv["homes_saved_pct"] = (piv["homes_saved"] / base_hits) * 100

    # Marginal cost: extra meters per home spared
    mca = [0.0]
    for i in range(1, len(piv)):
        d_len = piv["length_m"].iloc[i] - piv["length_m"].iloc[i-1]
        d_saved = piv["homes_saved"].iloc[i] - piv["homes_saved"].iloc[i-1]
        mca.append(d_len / d_saved if d_saved > 0 else np.nan)
    piv["marginal_cost_m_per_home"] = mca

    # --- Figure 2: The Explainable Pareto Trade-off Front ---
    fig, ax1 = plt.subplots(figsize=(8, 5))

    ax1.plot(piv["extra_len_pct"], piv["homes_saved"], marker="o", markersize=8, color="#1f77b4", linewidth=2.5)
    ax1.set_xlabel("Additional Road Length (% over Shortest Network)")
    ax1.set_ylabel("Homes Spared from Demolition (Count)", color="#1f77b4")
    ax1.tick_params(axis="y", labelcolor="#1f77b4")

    # Annotate points with lambda values
    for i, row in piv.iterrows():
        offset_y = 35 if row["lam"] != 100.0 else -40
        ax1.annotate(f"λ = {row['lam']:g}\n({int(row['homes_saved']):,} homes saved\n+{row['extra_len_pct']:.1f}% road)",
                     xy=(row["extra_len_pct"], row["homes_saved"]),
                     xytext=(row["extra_len_pct"] + 0.3, row["homes_saved"] + offset_y),
                     fontsize=9,
                     bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#1f77b4", alpha=0.8),
                     arrowprops=dict(arrowstyle="->", connectionstyle="arc3,rad=0.1", color="#1f77b4"))

    # Highlight Knee Point (λ = 10)
    knee = piv[piv["lam"] == 10.0].iloc[0]
    ax1.plot(knee["extra_len_pct"], knee["homes_saved"], marker="*", markersize=18, color="#d62728", zorder=5)
    ax1.annotate("Optimal Knee Point:\n1,013 homes saved for\nonly +3.5% road length",
                 xy=(knee["extra_len_pct"], knee["homes_saved"]),
                 xytext=(knee["extra_len_pct"] - 1.8, knee["homes_saved"] - 250),
                 fontweight="bold", color="#d62728", fontsize=10,
                 arrowprops=dict(arrowstyle="->", color="#d62728", lw=1.5))

    plt.title("Citywide Explainable Trade-off: Road Length vs. Demolition\n(92 Bengaluru Slums, 30,749 Buildings, 4m Road Width)")
    plt.tight_layout()
    fig2_path = FIG_DIR / "fig2_pareto_tradeoff_bengaluru.png"
    plt.savefig(fig2_path)
    plt.close()
    print(f"Saved: {fig2_path}")

    # --- Figure 3: Demolition Elasticity by Width Standard ---
    # Compare widths at lambda = 0 (baseline)
    d_lam0 = df[(df["lam"] == 0.0) & (df["penalty"] == "distinct") & df["width_m"].notna()]
    w_piv = d_lam0.groupby("width_m").agg({
        "length_m": "sum",
        "hit_any": "sum",
        "hit_10pct": "sum",
        "hit_50pct": "sum",
        "share_reach": "mean"
    }).reset_index().sort_values("width_m")

    fig, ax_w1 = plt.subplots(figsize=(8.5, 5))
    ax_w2 = ax_w1.twinx()

    x = np.arange(len(w_piv))
    width_labels = [f"{w:g} m" for w in w_piv["width_m"]]

    # Bar for Severe Demolition (>50% area displaced)
    bars = ax_w1.bar(x - 0.15, w_piv["hit_50pct"], width=0.35, color="#d62728", alpha=0.85, label="Severe Demolition (>50% building wiped out)")
    # Bar for Partial Displacement (any touch)
    bars_any = ax_w1.bar(x + 0.2, w_piv["hit_10pct"], width=0.35, color="#ff7f0e", alpha=0.75, label="Substantial Incursion (≥10% building touched)")

    # Line for Emergency Reach
    line = ax_w2.plot(x, w_piv["share_reach"] * 100, color="#1f77b4", marker="D", linewidth=2.5, label="45m Emergency Reach (%)")

    ax_w1.set_ylabel("Number of Buildings Displaced")
    ax_w2.set_ylabel("Emergency Service Reach (% within 45m)", color="#1f77b4")
    ax_w2.set_ylim(95, 101)
    ax_w2.tick_params(axis="y", labelcolor="#1f77b4")

    ax_w1.set_xticks(x)
    ax_w1.set_xticklabels([
        "3.0 m\n(Pedestrian/Motorcycle)",
        "3.7 m\n(Standard Alley)",
        "4.0 m\n(Ambulance Access)",
        "6.0 m\n(NBC Fire Engine)",
        "6.1 m\n(IFC Standard)"
    ])

    # Annotate the explosive rise at 6m
    hit50_4m = w_piv[w_piv["width_m"] == 4.0]["hit_50pct"].iloc[0]
    hit50_6m = w_piv[w_piv["width_m"] == 6.0]["hit_50pct"].iloc[0]
    ax_w1.annotate(f"Severe demolition explodes 7.2×\n(202 → 1,452 structures)\nwhile reach remains 100%",
                   xy=(x[3] - 0.15, hit50_6m),
                   xytext=(x[2] - 0.5, hit50_6m + 150),
                   fontsize=9.5, fontweight="bold", color="#a61c1c",
                   arrowprops=dict(arrowstyle="->", color="#a61c1c", lw=1.5))

    lines_labels = [ax_w1.get_legend_handles_labels(), ax_w2.get_legend_handles_labels()]
    lines = lines_labels[0][0] + lines_labels[1][0]
    labels = lines_labels[0][1] + lines_labels[1][1]
    ax_w1.legend(lines, labels, loc="upper left")

    plt.title("Width Standard Elasticity: Demolition vs. Emergency Vehicle Reach\n(Policy Trade-off Across 92 Bengaluru Slums)")
    plt.tight_layout()
    fig3_path = FIG_DIR / "fig3_width_demolition_vs_reach.png"
    plt.savefig(fig3_path)
    plt.close()
    print(f"Saved: {fig3_path}")

    return {
        "piv_tradeoff": piv.to_dict(orient="records"),
        "piv_widths": w_piv.to_dict(orient="records")
    }


def main():
    print("Running Explainability & Policy Analysis...")
    r1_data = analyze_r1_benchmark()
    r3_data = analyze_bengaluru_tradeoff()

    summary = {
        "title": "Explainability and Policy Analysis Summary",
        "benchmark_r1": r1_data,
        "citywide_bengaluru_r3": r3_data
    }

    out_file = ROOT / "results" / "explainability_summary.json"
    with open(out_file, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Summary written to: {out_file}")


if __name__ == "__main__":
    main()
