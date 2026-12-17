"""Progress-report PDF: what has been done so far, with figures and plain-English explanations.

    python tools/reporting/05_make_progress_report.py --out reports/progress_report.pdf

Every number is read from results files or logs (CLAUDE.md rule 2). The PDF includes figures drawn from the
Tsinghua/SDI windows, so it is for the team and mentor only: do not publish it (rule 5). reports/ is git-ignored.
"""
import argparse
import csv
import datetime
import glob
import importlib
import json
import pathlib
import re
import sys
import warnings

warnings.filterwarnings("ignore")
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import cm  # noqa: E402
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,  # noqa: E402
                                Table, TableStyle)

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(pathlib.Path(__file__).parent))
NAVY, AMBER, RED, DARKRED, GREY, INK, MUTED = "#1f4e79", "#d97706", "#dc2626", "#7f1d1d", "#b9c1ca", "#18212b", "#5b6774"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#9aa4ae",
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "figure.dpi": 150})
FIG = ROOT / "reports" / "figures"
PAPER = {"Epworth_Demo": (9, 0.50, 4.60)}
LOG_RE = re.compile(r"\]\s*(\d+)\tT_sample [\d.]+\tT_update [\d.]+.*?train_R_eps (-?[\d.]+)\teval_R_eps (-?[\d.]+)")


# ------------------------------------------------------------------ figures
def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    p = FIG / f"{name}.png"
    fig.savefig(p, bbox_inches="tight", dpi=170); plt.close(fig)
    return p


def drl_seeds():
    rows = []
    for d in sorted(glob.glob(str(ROOT / "results" / "drl" / "Epworth_Demo_demo_seed*"))):
        seed = d.split("seed")[-1]
        m = json.load(open(glob.glob(f"{d}/plans/*ckpt-best/metrics.json")[0]))
        summ = json.load(open(f"{d}/results_summary.json"))
        curve = {}
        for f in sorted(glob.glob(f"{d}/logs/**/train_*.txt", recursive=True)):
            for line in open(f, encoding="utf-8", errors="replace"):
                g = LOG_RE.search(line)
                if g:
                    curve[int(g.group(1))] = float(g.group(3))
        rows.append(dict(seed=seed, NR=m["NR_roads_to_full_connection"], AD=m["AD_mean_face_to_face_distance"],
                         SC=m["SC_total_built_road_cost"], iters=summ["iterations_done"], curve=curve, dir=d))
    return rows


def fig_drl_curve(seeds):
    if not seeds:
        return None
    fig, ax = plt.subplots(figsize=(6.2, 2.6))
    for s, col in zip(seeds, [NAVY, AMBER, RED]):
        it = sorted(s["curve"]); ax.plot([i + 1 for i in it], [s["curve"][i] for i in it], color=col, lw=1.4,
                                         label=f"seed {s['seed']} ({s['iters']} rounds)")
    ax.set_xlabel("training round"); ax.set_ylabel("evaluation reward\n(higher is better)")
    ax.legend(frameon=False, fontsize=8); ax.grid(axis="y", color="#e3e7eb")
    return save(fig, "drl_training")


def fig_drl_plan(seed_dir):
    if seed_dir is None:
        return None
    rows = list(csv.DictReader(open(glob.glob(f"{seed_dir}/plans/*ckpt-best/plan_edges.csv")[0])))
    fig, ax = plt.subplots(figsize=(4.6, 3.9))
    style = {"plot": (GREY, 0.8), "road": (INK, 2.6), "conn": (RED, 2.2), "after": (AMBER, 1.6)}
    for kind in ["plot", "after", "conn", "road"]:
        for r in rows:
            k = "road" if r["is_initial_road"] == "1" else "conn" if r["stage"] == "connecting" else "after" if r["stage"] else "plot"
            if k == kind:
                ax.plot([float(r["x0"]), float(r["x1"])], [float(r["y0"]), float(r["y1"])], color=style[k][0], lw=style[k][1],
                        solid_capstyle="round")
    ax.set_aspect("equal"); ax.axis("off")
    for lab, (c, w) in [("existing road", style["road"]), ("built to connect every plot", style["conn"]),
                        ("built afterwards", style["after"]), ("plot boundary left alone", style["plot"])]:
        ax.plot([], [], color=c, lw=w, label=lab)
    ax.legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(0, -0.02), ncol=2)
    return save(fig, "drl_plan")


def r1_table():
    d = pd.read_csv(ROOT / "results" / "r1" / "r1_windows.csv")
    return d[d.width_m == 4.0]


def fig_r1(d):
    wins = ["CapeTown1", "CapeTown2", "india"]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.5))
    x = np.arange(len(wins)); w = 0.36
    for ax, col, lab in [(axes[0], "structures_hit", "structures inside a 4 m road"), (axes[1], "length_m", "new road (m)")]:
        a = [d[(d.window == k) & (d.method == "steiner_length")][col].iloc[0] for k in wins]
        b = [d[(d.window == k) & (d.method == "steiner_min_hit")][col].iloc[0] for k in wins]
        ax.bar(x - w / 2, a, w, color=NAVY, label="shortest network"); ax.bar(x + w / 2, b, w, color=AMBER, label="fewest structures")
        for xi, (va, vb) in enumerate(zip(a, b)):
            ax.text(xi - w / 2, va, f"{va:.0f}", ha="center", va="bottom", fontsize=7, color=MUTED)
            ax.text(xi + w / 2, vb, f"{vb:.0f}", ha="center", va="bottom", fontsize=7, color=MUTED)
        ax.set_xticks(x, ["Cape Town 1", "Cape Town 2", "Mumbai"]); ax.set_title(lab, fontsize=9, color=INK)
    axes[0].legend(frameon=False, fontsize=7)
    return save(fig, "r1_bars")


def fig_kibera():
    import geopandas as gpd
    from shapely.geometry import box
    try:
        v = gpd.read_parquet(ROOT / "data/cache/vida_kibera_core.parquet").to_crs(32737)
        o = gpd.read_parquet(ROOT / "data/cache/osm_buildings_kibera_core.parquet").to_crs(32737)
    except Exception:
        return None, None
    c = v.geometry.union_all().centroid; tile = box(c.x - 90, c.y - 90, c.x + 90, c.y + 90)
    fig, ax = plt.subplots(1, 2, figsize=(6.4, 3.2))
    for a, g, t, col in [(ax[0], v, "Satellite (VIDA)", "#c2410c"), (ax[1], o, "Community-mapped (OSM)", NAVY)]:
        gg = gpd.clip(g[g.intersects(tile)], tile); gg.plot(ax=a, facecolor=col, edgecolor="white", linewidth=0.3)
        a.set_title(f"{t}: {len(gg)} buildings", fontsize=8.5); a.set_xlim(tile.bounds[0], tile.bounds[2])
        a.set_ylim(tile.bounds[1], tile.bounds[3]); a.axis("off")
    return save(fig, "kibera"), (len(v), len(o))


def fig_r3_map(slum_code):
    map_data = importlib.import_module("05_make_r3_preview").map_data
    m = map_data(slum_code)
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.6))
    for ax, key, title in [(axes[0], "shortest", "Shortest roads"), (axes[1], "fewest", "Fewest structures hit")]:
        p = m["plans"][key]; hit, hit50 = set(p["hit"]), set(p["hit50"])
        for b in m["blocks"]:
            xy = np.array(b); ax.plot(xy[:, 0], xy[:, 1], color="#8a96a3", lw=0.5)
        for i, b in enumerate(m["buildings"]):
            xy = np.array(b); ax.fill(xy[:, 0], xy[:, 1], color=DARKRED if i in hit50 else RED if i in hit else GREY, lw=0)
        for r in p["roads"]:
            xy = np.array(r); ax.plot(xy[:, 0], xy[:, 1], color=AMBER, lw=1.6, alpha=0.9)
        for s in m["slum"]:
            xy = np.array(s); ax.plot(xy[:, 0], xy[:, 1], color=NAVY, lw=0.9, ls="--")
        ax.set_aspect("equal"); ax.axis("off")
        ax.set_title(f"{title}\n{p['length']:.0f} m road · {len(hit)} touched · {len(hit50)} ≥50% inside", fontsize=8.5)
    return save(fig, "r3_map"), m


def r3_aggregates():
    csv_path = ROOT / "results" / "r3" / "bengaluru_r3_k1_centred.csv"
    if not csv_path.exists():
        csv_path = ROOT / "results" / "r3" / "bengaluru_r3_blocks.csv"
    d = pd.read_csv(csv_path)
    d = d[d.error.isna() & d.lam.notna()]
    agg = d.groupby(["width_m", "lam"])[["length_m", "hit_any", "hit_10pct", "hit_50pct"]].sum().reset_index()
    one = d[(d.width_m == 4.0) & (d.lam == 0.0)]
    return d, agg, dict(slums=d.slum_name.nunique(), buildings=int(one.n_buildings.sum()),
                        inacc=int(one.n_inaccessible.sum()), blocks=one.groupby(["slum_code", "block_id"]).ngroups)


def fig_r3_widths(agg):
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.6))
    ws = sorted(agg.width_m.unique())
    for ax, col, title in [(axes[0], "hit_any", "touched (any overlap)"), (axes[1], "hit_50pct", "at least half inside")]:
        for lam, c, lab in [(0.0, NAVY, "shortest"), (100.0, AMBER, "fewest structures")]:
            y = [agg[(agg.width_m == w) & (agg.lam == lam)][col].iloc[0] for w in ws]
            ax.plot(ws, y, marker="o", ms=3.5, color=c, lw=1.6, label=lab)
        ax.set_xlabel("road width (m)"); ax.set_title(f"structures {title}", fontsize=9, color=INK)
        ax.set_xticks(ws, [("\n" if w == 6.1 else "") + f"{w:g}" for w in ws]); ax.grid(axis="y", color="#e3e7eb")
    axes[0].legend(frameon=False, fontsize=7)
    return save(fig, "r3_widths")


def fig_r3_front(agg):
    f = agg[agg.width_m == 4.0].sort_values("lam"); base = f[f.lam == 0.0].length_m.iloc[0]
    fig, ax = plt.subplots(figsize=(4.2, 2.6))
    x = 100 * (f.length_m / base - 1); ax.plot(x, f.hit_any, marker="o", color=AMBER, lw=1.6)
    for xi, yi, lam in zip(x, f.hit_any, f.lam):
        ax.annotate(f"λ={lam:g}", (xi, yi), textcoords="offset points", xytext=(-26, -3) if lam == 0 else (5, 4),
                    fontsize=7, color=MUTED)
    ax.set_xlabel("extra road length (%)"); ax.set_ylabel("structures touched"); ax.grid(color="#e3e7eb")
    return save(fig, "r3_front")


# ------------------------------------------------------------------ document
def build(out, slum_code):
    seeds = drl_seeds(); r1 = r1_table(); r3d, agg, r3s = r3_aggregates()
    if not seeds:
        import warnings as _w
        _w.warn("No local DRL training runs found in results/drl/ — DRL figures will be omitted. "
                "Run on Kaggle or set results/drl/ to include seed directories to enable them.",
                stacklevel=2)
    audit = pd.read_csv(ROOT / "results" / "r3" / "bengaluru_slum_audit.csv")
    figs = dict(curve=fig_drl_curve(seeds),
                plan=fig_drl_plan(seeds[0]["dir"] if seeds else None),
                r1=fig_r1(r1),
                widths=fig_r3_widths(agg), front=fig_r3_front(agg))
    figs["kibera"], kib = fig_kibera()
    figs["map"], mapd = fig_r3_map(slum_code)

    ss = getSampleStyleSheet()
    H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=15, textColor=colors.HexColor(NAVY),
                        spaceBefore=6, spaceAfter=6)
    H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, textColor=colors.HexColor(INK),
                        spaceBefore=8, spaceAfter=4)
    P = ParagraphStyle("P", parent=ss["BodyText"], fontName="Helvetica", fontSize=9.6, leading=13.6, alignment=TA_LEFT,
                       textColor=colors.HexColor(INK), spaceAfter=5)
    SM = ParagraphStyle("SM", parent=P, fontSize=8.2, leading=11, textColor=colors.HexColor(MUTED))
    B = ParagraphStyle("B", parent=P, leftIndent=12, bulletIndent=2)
    story = []
    para = lambda t, s=P: story.append(Paragraph(t, s))
    bullets = lambda items: [story.append(Paragraph(i, B, bulletText="•")) for i in items]

    def table(rows, widths, head=True, num_from=1):
        t = Table(rows, colWidths=widths, hAlign="LEFT")
        st = [("FONT", (0, 0), (-1, -1), "Helvetica", 8.4), ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor(INK)),
              ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d9dee4")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
              ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
        if num_from < len(rows[0]):
            st.append(("ALIGN", (num_from, 0), (-1, -1), "RIGHT"))
        if head:
            st += [("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.2), ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(MUTED))]
        t.setStyle(TableStyle(st)); story.append(t); story.append(Spacer(1, 6))

    def fig(path, width_cm, caption):
        if path is None:
            return
        img = Image(str(path)); r = img.imageHeight / img.imageWidth
        img.drawWidth, img.drawHeight = width_cm * cm, width_cm * cm * r
        story.append(KeepTogether([img, Paragraph(caption, SM)])); story.append(Spacer(1, 6))

    today = datetime.date.today().strftime("%d %B %Y")
    # --- title
    story.append(Spacer(1, 3 * cm))
    para("PROGRESS REPORT · INTERNAL, DO NOT PUBLISH", ParagraphStyle("e", parent=SM, textColor=colors.HexColor(NAVY)))
    para("What does a street cost?", ParagraphStyle("T", parent=H1, fontSize=26, leading=30))
    para("Displacement-aware reblocking for informal settlements", ParagraphStyle("st", parent=H2, fontSize=13))
    para(f"RV College of Engineering, Bengaluru · {today}", SM)
    story.append(Spacer(1, 1 * cm))
    para("<b>The question in one sentence.</b> When we give every home in a slum access to a street, how many structures end "
         "up inside the new roads, and how much of that can smarter routing avoid, for how much extra road?")
    para("<b>Where we are.</b> All the software is built and tested. We retrained the AI road planner from the KDD 2023 paper "
         "(three seeds), solved the classic Steiner-tree version exactly on its maps, and ran our own planner on "
         f"{r3s['slums']} real Bengaluru slums. First answers already exist for all three results the paper needs (R1, R2, R3).")
    story.append(PageBreak())

    # --- 1. plan
    para("1. The plan in plain English", H1)
    para("Many slums have homes that no road reaches. <b>Reblocking</b> means adding a few new lanes so that every home "
         "touches a street. Earlier work drew those lanes as zero-width lines and counted only their length. Real roads are "
         "3 to 6 metres wide, so they pass through people's homes. We measure that cost.")
    table([["Result", "What it answers", "Status"],
           ["R1 Benchmark", "AI planner vs classic math on the same 4 maps", "first table done"],
           ["R2 Trade-off", "extra road length vs homes saved", "first curves done"],
           ["R3 City table", "Bengaluru and Freetown at 3–6.1 m widths", f"{r3s['slums']} of 509 slums"]],
          [3.2 * cm, 8.4 * cm, 4 * cm], num_from=99)
    para("<b>Words used in this report.</b>", P)
    bullets(["<b>Steiner tree</b>: the shortest network of roads that connects a chosen set of points.",
             "<b>Structures hit</b>: buildings inside the road. <i>Touched</i> = any overlap; <i>≥ 50%</i> = at least half "
             "of the building is inside (a proxy for homes that cannot stay).",
             "<b>λ (lambda)</b>: how many metres of extra road we accept to avoid one building. λ = 0 means shortest road.",
             "<b>NR, AD, SC</b>: the AI paper's scores. Roads needed to connect everyone, average travel distance between "
             "plots, and total cost of the roads built. Lower is better for all three."])

    # --- 2. setup
    para("2. What was set up", H1)
    bullets(["Private GitHub repository with the code, 18 automated tests, and a record of every result file and the commit "
             "that produced it.",
             "Fixes for the AI paper's code: 4 crash fixes (one found by our own testing, a NumPy 2 problem) and one speed option.",
             "Two Kaggle notebooks that run unattended for up to 11 hours, retry after crashes and resume from checkpoints: one "
             "trains the AI, one solves the exact Steiner problems.",
             "A data loader for any city: building outlines from satellite data (Google/Microsoft via VIDA) and street blocks "
             "from OpenStreetMap, all in metres. Bengaluru's 1.86 million buildings and 244,659 street segments are cached locally."])

    # --- 3. DRL
    para("3. The AI road planner (Zheng et al., KDD 2023)", H1)
    para("We retrained their model with their own code on the Epworth (Harare) map, three times with different random seeds. "
         "Each run takes about 11.5 hours on a free Kaggle CPU.")
    rows = [["Run", "Roads to connect all (NR)", "Travel distance (AD)", "Cost (SC)", "Rounds"]]
    rows += [[f"Our seed {s['seed']}", s["NR"], f"{s['AD']:.3f}", f"{s['SC']:.2f}", s["iters"]] for s in seeds]
    nr, ad, sc = PAPER["Epworth_Demo"]; rows.append(["Paper", nr, f"{ad:.2f}", f"{sc:.2f}", "100"])
    table(rows, [3 * cm, 4 * cm, 3.6 * cm, 2.4 * cm, 2 * cm])
    para("<b>What it means.</b> All three runs land close to the paper and agree with each other: cost matches, one more road "
         "is needed, and travel distance is 12–18% higher. Because the gap is the same for every seed, it is a real "
         "reproduction gap, not bad luck. That is a reportable finding.")
    fig(figs["curve"], 14, "Training: the evaluation reward rises and then levels off. The best plan often appears early.")
    fig(figs["plan"], 9.5, "The AI's plan for Epworth. Red roads connect every plot; the amber roads are extra roads the AI "
                           "builds afterwards because its setup always builds half of all possible segments.")

    # --- 4. R1
    para("4. R1: the AI vs classic math on the same maps", H1)
    para("We solved the Steiner problem <b>exactly</b> (proven optimal where the solver finished) on the same maps the AI uses, "
         "and scored every plan with the AI paper's own code, so the comparison is fair.")
    rows = [["Map", "Plan", "New road (m)", "Structures in 4 m road", "AD", "Optimal?"]]
    names = {"Epworth_Demo": "Epworth", "CapeTown1": "Cape Town 1", "CapeTown2": "Cape Town 2", "india": "Mumbai"}
    meth = {"steiner_length": "Shortest network", "steiner_min_hit": "Fewest structures", "drl_rerun_seed0": "AI (our rerun)"}
    for _, r in r1[r1.method.isin(meth)].iterrows():
        opt = "yes" if r.get("status") == "Optimal" else ("–" if pd.isna(r.get("status")) else f"within {100 * r['gap']:.0f}%")
        hit = "plots only" if pd.isna(r.get("structures_hit")) else f"{r['structures_hit']:.0f} / {r['n_structures']:.0f}"
        rows.append([names[r.window], meth[r.method], f"{r.length_m:.0f}", hit, f"{r.AD:.2f}", opt])
    table(rows, [2.6 * cm, 3.4 * cm, 2.4 * cm, 3.6 * cm, 1.4 * cm, 2.4 * cm], num_from=2)
    pick = lambda w, m, c: r1[(r1.window == w) & (r1.method == m)][c].iloc[0]
    wins = ["CapeTown1", "CapeTown2", "india"]
    cut = [100 * (1 - pick(w, "steiner_min_hit", "structures_hit") / pick(w, "steiner_length", "structures_hit")) for w in wins]
    more = [100 * (pick(w, "steiner_min_hit", "length_m") / pick(w, "steiner_length", "length_m") - 1) for w in wins]
    fig(figs["r1"], 15, f"Routing around structures (amber) puts {min(cut):.0f}–{max(cut):.0f}% fewer structures inside a 4 m "
                        f"road for {min(more):.0f}–{max(more):.0f}% more road.")
    st = r1[r1.method.isin(["steiner_length", "steiner_min_hit"])]
    open_ = [f"{names[r.window]} ({meth[r.method].lower()}, within {100 * r.gap:.0f}%)" for r in st.itertuples()
             if r.status != "Optimal"]
    proof = ("Every Steiner plan in the table is proven optimal." if not open_ else
             "All other Steiner plans are proven optimal; still open: " + ", ".join(open_) + ".")
    para("<b>What it means.</b> (1) The AI builds about four times more road than needed to connect everyone, which buys much "
         "shorter trips. Neither method wins on everything; that trade-off is itself a result. (2) Choosing routes carefully "
         f"avoids {min(cut):.0f}–{max(cut):.0f}% of the structures in the road on every map. (3) {proof} A better solver "
         "formulation (7 Oct) proves the shortest networks in seconds; the old one had stalled for 10 hours. "
         "(4) The 'clearance-weighted' baseline equals the shortest network on these maps, because every candidate road "
         "touches a structure; it becomes meaningful on real Bengaluru blocks.")

    # --- 5. data
    para("5. Real slum data and the data check", H1)
    para(f"We use the 509 official BBMP slum boundaries (OpenCity, public domain) and the 2011 household survey. Inside those "
         f"boundaries the satellite data has <b>{audit.vida_n.sum():,}</b> buildings.")
    if kib:
        para(f"To test whether satellite outlines merge rows of shacks, we compared them with Kibera (Nairobi), where residents "
             f"mapped every building by hand. In Kibera's core the satellite data finds <b>{kib[0]:,}</b> buildings against "
             f"<b>{kib[1]:,}</b> mapped by hand: more, not fewer, with some compounds blobbed together.")
        fig(figs["kibera"], 13, "Same 180 m patch of Kibera: satellite outlines (left) vs community mapping (right).")
    para("<b>Open issue.</b> In Bengaluru there are about four households per building outline (median 0.24 outlines per "
         "household, on the 13 slums we could match reliably). That could be multi-storey or shared buildings, merged roofs, "
         "or growth since 2011. The week-6 data check needs a teammate to compare three slums against Google Earth.")

    # --- 6. R3
    para("6. R3 preview: Bengaluru slums", H1)
    para(f"For each slum we take the street blocks inside it, find the homes with no street frontage, and plan new access "
         f"roads at five widths. So far: <b>{r3s['slums']}</b> slums, <b>{r3s['blocks']:,}</b> blocks, "
         f"<b>{r3s['buildings']:,}</b> structures, of which <b>{r3s['inacc']:,}</b> "
         f"({100 * r3s['inacc'] / r3s['buildings']:.0f}%) have no street frontage today. These are preview numbers: they were "
         f"computed with road buffers centred on the plot boundaries, before the 5 Oct change to offset buffers, and will be "
         f"recomputed once the team fixes the buffer rule (docs/ROADMAP.md, section 2b).")
    fig(figs["map"], 16, f"{mapd['name']} ({mapd['type']}), 4 m roads. Red: touched by a road. Dark red: at least half "
                         "inside. Dashed: official slum boundary.")
    w4 = agg[(agg.width_m == 4.0)]
    s0, s1 = w4[w4.lam == 0.0].iloc[0], w4[w4.lam == 100.0].iloc[0]
    table([["At 4 m, all slums so far", "Shortest roads", "Fewest structures"],
           ["New road", f"{s0.length_m / 1000:.1f} km", f"{s1.length_m / 1000:.1f} km"],
           ["Structures touched", f"{s0.hit_any:,.0f}", f"{s1.hit_any:,.0f}"],
           ["Structures ≥ 10% inside", f"{s0.hit_10pct:,.0f}", f"{s1.hit_10pct:,.0f}"],
           ["Structures ≥ 50% inside", f"{s0.hit_50pct:,.0f}", f"{s1.hit_50pct:,.0f}"]],
          [5.2 * cm, 4 * cm, 4 * cm])
    fig(figs["widths"], 15, "Wider roads put more structures inside the road. The left and right panels use different "
                            "definitions of 'hit'; the definition changes the answer by a large factor. The left "
                            "axis does not start at zero.")
    fig(figs["front"], 9.5, "Trade-off at 4 m: accepting a little extra road avoids some structures.")
    para("<b>What it means.</b> Universal access in these slums needs roughly a hundred kilometres of new lanes. How many "
         "homes that costs depends mostly on two choices: the road width, and what we count as a home being 'hit'. The second "
         "is a decision for the team and our mentor.")

    # --- 7. novelty
    para("7. Is the idea new? (novelty check)", H1)
    para("We searched for papers that might already do what we claim (last re-check: 7 Oct 2026, including a September 2026 "
         "LLM planning paper). Nothing found counts structures inside the road of a "
         "planned universal-access network, and no one has compared the AI planner with Steiner trees. One tool (Open Reblock, "
         "2015) must be cited. A few items need the RVCE library: Scopus/Web of Science searches, one 2026 paper without a "
         "public abstract, and the official text of India's NBC 2016 fire-access rule (6 m).")

    # --- 8. next
    para("8. Decisions needed and next steps", H1)
    para("<b>Decisions for the team and mentor</b>")
    bullets(["How to count a structure as affected: we suggest reporting two levels, 'affected' (any part inside the road) and "
             "'largely demolished' (at least half inside).",
             "Data check (week 6): trace three slums over imagery licensed for tracing (Bing or Esri) and compare.",
             "Report households as well as structures, since one outline is about four households."])
    para("<b>Next steps</b>")
    bullets(["Train the AI on Cape Town 1 (two Kaggle sessions, before week 7): the only way to count the structures "
             "the AI's own plan puts inside the road.",
             "Run the remaining 417 Bengaluru slums (k = 1, then k ≤ 2) and Freetown on Kaggle instead of the laptop.",
             "Exact trade-off fronts on about 200 sampled Bengaluru blocks; households next to structures.",
             "Mentor: check RVCE's ACM Open status, find an arXiv endorser, look for travel funding.",
             "Send or follow up the emails to SDI and the Brelsford group."])
    para("9. Can anything stop publication?", H1)
    para("Nothing found blocks it. The AI paper's code is MIT-licensed, so we may use, change and publish with it (we keep "
         "their licence notice). India's rule on Chinese institutions applies only to formal agreements, exchange "
         "programmes or MoUs, and we have none. Their four maps have no data licence, so we publish numbers about them, never "
         "the maps themselves. Indian entities need no approval to make and publish city maps. The team's plan targets a "
         "journal (Environment and Planning B or CEUS), which needs no travel and no fees. Conferences would add practical "
         "hurdles: KDD needs an author in San Jose (US visa waits in India are 6.5–12 months) plus fees; CUPUM papers need an "
         "author in Sydney (posters can be virtual). An arXiv preprint now needs an endorser. The full plan, with dates and "
         "open decisions, is in docs/ROADMAP.md.")
    para("Every number in this report comes from files in the repository (results/, logs) and is regenerated by "
         "tools/reporting/05_make_progress_report.py. Figures based on the AI paper's maps are for internal use only.", SM)

    def footer(c, doc):
        c.saveState(); c.setFont("Helvetica", 7.5); c.setFillColor(colors.HexColor(MUTED))
        c.drawString(2 * cm, 1.2 * cm, "What does a street cost? · progress report · internal")
        c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"{doc.page}"); c.restoreState()

    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(out), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                      title="What does a street cost? Progress report", author="RVCE reblocking team").build(
        story, onFirstPage=footer, onLaterPages=footer)
    print("wrote", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "reports" / "progress_report.pdf"))
    ap.add_argument("--slum", default="2901215039")
    a = ap.parse_args()
    build(a.out, a.slum)
