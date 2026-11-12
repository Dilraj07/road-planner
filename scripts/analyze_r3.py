"""Analyze city-wide Bengaluru R3 results (counts of slums and blocks are computed, never typed).

Generates:
- results/r3/table3_city_summary.csv and .tex (city-wide totals per width standard, k, and buffer mode)
- results/r3/r3_data_checks.json (duplicates dropped, slum and block counts, blocks not fully connected)
- reports/figures/fig5_width_elasticity.pdf and .png (displacement vs width curves and trade-offs)

Rows are keyed on (slum_code, slum_name, block_id, width_m, lam). The slum boundary file holds REDDY_PALYA
(2901219090) twice with identical geometry (OBJECTID 86 and 87), so two shards solved it and every config CSV
carries its 3 blocks twice; exact duplicate rows are dropped here before any total is taken.
"""
import json
import os
import pathlib
import re
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS_R3 = ROOT / "results" / "r3"
REPORTS_FIG = ROOT / "reports" / "figures"
REPORTS_FIG.mkdir(parents=True, exist_ok=True)

WIDTH_NAMES = {
    3.0: "3.0 m (Minimum path)",
    3.7: "3.7 m (Intermediate)",
    4.0: "4.0 m (Cape Town By-law s.12)",
    6.0: "6.0 m (Indian NBC 2016 Fire)",
    6.1: "6.1 m (IFC 503.2.1 Emergency)"
}

KEY = ["slum_code", "slum_name", "block_id", "width_m", "lam"]
SLUM = ["slum_code", "slum_name"]
BLOCK = ["slum_code", "slum_name", "block_id"]


def slum_type(value) -> str:
    """'Notified' / 'Non-Notified' / 'Unknown' from the source's spellings (Notofied, Non_Notified, Non Notified...)."""
    s = re.sub(r"[^a-z]", "", str(value).lower())
    if s.startswith("non"):
        return "Non-Notified"
    if s.startswith("not"):
        return "Notified"
    return "Unknown"


def clean(df: pd.DataFrame):
    """Drop error rows and duplicate rows. Returns (solved rows, checks dict); the checks say what was dropped."""
    checks = dict(rows_in=int(len(df)))
    df = df[df.error.isna() | (df.error == "")]
    checks["error_rows_dropped"] = checks["rows_in"] - int(len(df))
    n = len(df)
    df = df.drop_duplicates()
    checks["exact_duplicate_rows_dropped"] = n - int(len(df))
    solved = df[df.lam.notna()]
    n = len(solved)
    solved = solved.drop_duplicates(KEY)
    checks["conflicting_duplicate_rows_dropped"] = n - int(len(solved))   # same key, different values (expected 0)
    checks["slums_with_rows"] = int(df[SLUM].drop_duplicates().shape[0])
    slums = solved.drop_duplicates(SLUM)
    types = slums.slum_type.map(slum_type).value_counts()
    checks["slums_with_solved_blocks"] = int(len(slums))
    checks["slums_with_solved_blocks_by_type"] = {k: int(types.get(k, 0)) for k in ("Notified", "Non-Notified", "Unknown")}
    checks["blocks_solved"] = int(solved[BLOCK].drop_duplicates().shape[0])
    unc = solved[solved.all_terminals_connected.astype(str).str.lower() == "false"][BLOCK].drop_duplicates()
    checks["blocks_not_fully_connected"] = [
        dict(slum_code=None if pd.isna(r.slum_code) else str(int(r.slum_code)), slum_name=r.slum_name,
             block_id=int(r.block_id)) for r in unc.itertuples()]
    checks["note_not_fully_connected"] = ("included in the totals with their partial plans (a terminal has no path "
                                          "to the street in the candidate graph)")
    return solved.copy(), checks


def load_data():
    files = {
        ("k1", "centred"): RESULTS_R3 / "bengaluru_r3_k1_centred.csv",
        ("k1", "best"): RESULTS_R3 / "bengaluru_r3_k1_best.csv",
        ("k2", "centred"): RESULTS_R3 / "bengaluru_r3_k2_centred.csv"
    }
    dfs, checks = {}, {}
    for (k_mode, buf_mode), path in files.items():
        if path.exists():
            dfs[(k_mode, buf_mode)], checks[f"{k_mode}_{buf_mode}"] = clean(pd.read_csv(path))
    return dfs, checks


def n_slum_polygons():
    """Slum polygons in the input (one audit row per polygon), or None if the audit file is missing."""
    audit = RESULTS_R3 / "bengaluru_slum_audit.csv"
    return int(len(pd.read_csv(audit))) if audit.exists() else None

def caption(checks) -> str:
    """Table 3 caption from the k = 1 centred counts (the main-text regime)."""
    c = checks.get("k1_centred") or next(iter(checks.values()))
    t = c["slums_with_solved_blocks_by_type"]
    n_poly = n_slum_polygons()
    of = f" of {n_poly:,} slum polygons" if n_poly else ""
    unc = len(c["blocks_not_fully_connected"])
    text = (f"City-wide new road length and structures affected (in the right-of-way) in Bengaluru: "
            f"{c['blocks_solved']:,} street blocks in {c['slums_with_solved_blocks']:,} slums with at least one "
            f"analysed block{of} ({t['Notified']} notified, {t['Non-Notified']} non-notified"
            + (f", {t['Unknown']} with no type in the source" if t["Unknown"] else "") + ").")
    if unc:
        text += (f" {unc} block{'s' if unc > 1 else ''} with a building not connected to the street "
                 f"{'are' if unc > 1 else 'is'} included with partial plans.")
    return text


def generate_table3(dfs, checks):
    print("Generating Table 3 (City-wide Bengaluru Summary)...")
    summary_rows = []
    
    # We want city totals for each regime across widths and lambdas
    # Primary regime for main text: k=1, buffer=centred
    # Comparisons: k=2 (looser access target), buffer=best (offset buffer)
    
    regimes = [
        ("Full Access (k=1, Centred)", "k1", "centred"),
        ("Full Access (k=1, Offset/Best)", "k1", "best"),
        ("Looser Access (k<=2, Centred)", "k2", "centred"),
    ]
    
    for label, km, bm in regimes:
        if (km, bm) not in dfs:
            continue
        df = dfs[(km, bm)]
        
        for w in sorted(df.width_m.unique()):
            # Focus on lambda = 0 (shortest / unpenalised) and lambda = 10 (routing avoids displacement)
            for lam in [0.0, 10.0]:
                sub = df[(df.width_m == w) & (df.lam == lam)]
                if len(sub) == 0:
                    continue
                
                total_km = sub.length_m.sum() / 1000.0
                total_any = sub.hit_any.sum()
                total_50pct = sub.hit_50pct.sum()
                n_blocks = sub[BLOCK].drop_duplicates().shape[0]
                n_slums = sub[SLUM].drop_duplicates().shape[0]
                n_unc = int((sub.all_terminals_connected.astype(str).str.lower() == "false").sum())
                
                summary_rows.append({
                    "Regime": label,
                    "Width (m)": w,
                    "Policy Width": WIDTH_NAMES.get(w, f"{w}m"),
                    "Lambda (Penalty)": lam,
                    "Routing Strategy": "Length-only (Shortest)" if lam == 0 else "Displacement-aware (λ=10)",
                    "Slums": n_slums,
                    "Blocks": n_blocks,
                    "New Road (km)": round(total_km, 1),
                    "Structures Affected (Any)": int(total_any),
                    "Structures Inside (≥50%)": int(total_50pct),
                    "Blocks Not Fully Connected": n_unc,
                })
                
    summary_df = pd.DataFrame(summary_rows)
    csv_out = RESULTS_R3 / "table3_city_summary.csv"
    summary_df.to_csv(csv_out, index=False)
    print(f"Saved: {csv_out}")
    
    # Generate clean LaTeX table
    tex_out = RESULTS_R3 / "table3_city_summary.tex"
    with open(tex_out, "w", encoding="utf-8") as f:
        f.write("% Table 3: City-Wide Reblocking Infrastructure and Displacement in Bengaluru\n")
        f.write("\\begin{table*}[t]\n\\centering\\small\n")
        f.write(f"\\caption{{{caption(checks)}}}\n")
        f.write("\\label{tab:bengaluru_city_r3}\n")
        f.write("\\begin{tabular}{llrcccc}\n\\toprule\n")
        f.write("Access Target & Road Standard & Width & Routing Mode & New Road & Affected & Inside $\\ge 50\\%$ \\\\\n")
        f.write(" & & (m) & & (km) & (Any Overlap) & (Demolished) \\\\\n\\midrule\n")
        
        current_regime = None
        for _, r in summary_df.iterrows():
            if r["Regime"] != current_regime:
                if current_regime is not None:
                    f.write("\\midrule\n")
                current_regime = r["Regime"]
            f.write(f"{r['Regime'].split(' (')[0]} & {r['Policy Width'].split(' (')[1].replace(')', '')} & {r['Width (m)']:.1f} & "
                    f"{'Shortest' if r['Lambda (Penalty)'] == 0 else 'Displacement-aware'} & "
                    f"{r['New Road (km)']:,.1f} & {r['Structures Affected (Any)']:,} & {r['Structures Inside (≥50%)']:,} \\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n\\end{table*}\n")
    print(f"Saved: {tex_out}")
    return summary_df

def generate_figure5(dfs):
    print("Generating Figure 5 (Width Elasticity & Policy Trade-off Curves)...")
    plt.rcParams.update({
        "font.family": "serif",
        "font.size": 10,
        "axes.labelsize": 11,
        "axes.titlesize": 11,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 9,
        "figure.titlesize": 13,
        "lines.linewidth": 1.8,
        "lines.markersize": 6
    })

    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    
    # 1. Panel A: Width Elasticity (Structures Affected vs Road Width)
    ax1 = axes[0]
    df_k1 = dfs.get(("k1", "centred"))
    if df_k1 is not None:
        widths = sorted(df_k1.width_m.unique())
        for lam, col, label, style in [
            (0.0, "#d95f02", "Shortest (λ=0)", "o-"),
            (10.0, "#1b9e77", "Displacement-aware (λ=10)", "s-"),
            (100.0, "#7570b3", "Max avoidance (λ=100)", "^--")
        ]:
            hits_by_w = [df_k1[(df_k1.width_m == w) & (df_k1.lam == lam)].hit_any.sum() for w in widths]
            ax1.plot(widths, hits_by_w, style, color=col, label=label)
            
        ax1.set_xlabel("Road Width Standard (m)")
        ax1.set_ylabel("Total Structures in Right-of-Way")
        ax1.set_title("(a) Width Elasticity of Displacement\n(Bengaluru, k=1, Centred)")
        ax1.grid(True, linestyle=":", alpha=0.6)
        ax1.legend(loc="upper left")
        
        # Annotate policy standards
        for w, text in [(3.0, "3m (Path)"), (4.0, "4m (By-law)"), (6.0, "6m (Fire)")]:
            ax1.axvline(w, color="gray", linestyle="--", alpha=0.4)
            ax1.text(w, ax1.get_ylim()[0] + (ax1.get_ylim()[1] - ax1.get_ylim()[0])*0.03, f" {text}", rotation=90, verticalalignment="bottom", fontsize=8, color="#444")

    # 2. Panel B: Access Target (k=1 full frontage vs k<=2 Soman et al. target)
    ax2 = axes[1]
    df_k2 = dfs.get(("k2", "centred"))
    if df_k1 is not None and df_k2 is not None:
        widths = sorted(df_k1.width_m.unique())
        km_k1 = [df_k1[(df_k1.width_m == w) & (df_k1.lam == 10.0)].length_m.sum() / 1000.0 for w in widths]
        km_k2 = [df_k2[(df_k2.width_m == w) & (df_k2.lam == 10.0)].length_m.sum() / 1000.0 for w in widths]
        
        ax2.plot(widths, km_k1, "o-", color="#2b83ba", label="Full Frontage (k=1)")
        ax2.plot(widths, km_k2, "s--", color="#fdae61", label="Looser Access (k≤2)")
        
        ax2.set_xlabel("Road Width Standard (m)")
        ax2.set_ylabel("Total New Road Length (km)")
        ax2.set_title("(b) Infrastructure Cost by Access Target\n(Bengaluru, λ=10)")
        ax2.grid(True, linestyle=":", alpha=0.6)
        ax2.legend(loc="upper left")

    # 3. Panel C: Structures Saved by Routing across Widths
    ax3 = axes[2]
    if df_k1 is not None:
        widths = sorted(df_k1.width_m.unique())
        saved_pct = []
        extra_len_pct = []
        for w in widths:
            h0 = df_k1[(df_k1.width_m == w) & (df_k1.lam == 0.0)].hit_any.sum()
            h10 = df_k1[(df_k1.width_m == w) & (df_k1.lam == 10.0)].hit_any.sum()
            l0 = df_k1[(df_k1.width_m == w) & (df_k1.lam == 0.0)].length_m.sum()
            l10 = df_k1[(df_k1.width_m == w) & (df_k1.lam == 10.0)].length_m.sum()
            
            saved_pct.append((h0 - h10) / h0 * 100.0 if h0 > 0 else 0)
            extra_len_pct.append((l10 - l0) / l0 * 100.0 if l0 > 0 else 0)
            
        x = np.arange(len(widths))
        width_bar = 0.35
        ax3.bar(x - width_bar/2, saved_pct, width_bar, label="Structures Saved (%)", color="#1b9e77", alpha=0.85)
        ax3.bar(x + width_bar/2, extra_len_pct, width_bar, label="Extra Road Length (%)", color="#d95f02", alpha=0.85)
        
        ax3.set_xticks(x)
        ax3.set_xticklabels([f"{w}m" for w in widths])
        ax3.set_xlabel("Road Width Standard")
        ax3.set_ylabel("Percentage (%)")
        ax3.set_title("(c) Trade-off Efficiency Across Standards\n(λ=0 vs λ=10)")
        ax3.grid(True, linestyle=":", alpha=0.6)
        ax3.legend(loc="upper right")

    plt.tight_layout()
    pdf_path = REPORTS_FIG / "fig5_width_elasticity.pdf"
    png_path = REPORTS_FIG / "fig5_width_elasticity.png"
    plt.savefig(pdf_path, bbox_inches="tight")
    plt.savefig(png_path, bbox_inches="tight", dpi=300)
    plt.close()
    print(f"Saved: {pdf_path}")
    print(f"Saved: {png_path}")

def main():
    dfs, checks = load_data()
    if not dfs:
        print("Error: No R3 data found in results/r3/")
        return
    checks_out = RESULTS_R3 / "r3_data_checks.json"
    checks_out.write_text(json.dumps(dict(slum_polygons_in_input=n_slum_polygons(), configs=checks), indent=2) + "\n",
                          encoding="utf-8")
    print(f"Saved: {checks_out}")
    summary = generate_table3(dfs, checks)
    generate_figure5(dfs)
    print("\nDone! City-wide Bengaluru analysis complete.")

if __name__ == "__main__":
    main()
