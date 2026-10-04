"""One-page HTML summary of a DRL baseline run (R1, row "DRL planner").

    python tools/drl/make_drl_summary.py results/drl/Epworth_Demo_demo_seed0

Reads the run's plan export, metrics and training logs; writes <run>/summary.html (git-ignored with
the run: it draws Tsinghua/SDI-derived geometry, so do not publish it). Paper numbers are typed from
Zheng et al. (KDD 2023), Table "overall results", Harare column (repo asset overall_results.png).
"""
import csv
import glob
import html
import json
import pathlib
import re
import sys

# Zheng et al. 2023, overall results, Harare (= Epworth window). (NR, AD, SC); None = not reported.
PAPER_HARARE = [
    ("Random (masked)", 10, 1.00, 6.13),
    ("MST (masked)", 11, 0.59, 5.57),
    ("GA-G (masked)", 11, 0.58, 4.60),
    ("HS-MC (masked)", 13, 0.62, 5.31),
    ("DRL-GNN (paper)", 9, 0.50, 4.60),
    ("Build all roads", None, 0.47, 11.50),
]
LOG_RE = re.compile(r"\]\s*(\d+)\tT_sample ([\d.]+)\tT_update ([\d.]+).*?train_R_eps (-?[\d.]+)\teval_R_eps (-?[\d.]+)")


def curve(run):
    rows = {}
    for f in sorted(glob.glob(str(run / "logs" / "**" / "train_*.txt"), recursive=True)):
        for line in open(f, encoding="utf-8", errors="replace"):
            m = LOG_RE.search(line)
            if m:
                it = int(m.group(1))
                rows[it] = dict(it=it, t=float(m.group(2)) + float(m.group(3)),
                                train=float(m.group(4)), eval=float(m.group(5)))
    return [rows[k] for k in sorted(rows)]


def plan_svg(edges, w=520, pad=14):
    xs = [float(e[k]) for e in edges for k in ("x0", "x1")]
    ys = [float(e[k]) for e in edges for k in ("y0", "y1")]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    s = (w - 2 * pad) / max(x1 - x0, y1 - y0)
    h = (y1 - y0) * s + 2 * pad
    px = lambda x: pad + (float(x) - x0) * s
    py = lambda y: h - pad - (float(y) - y0) * s
    layers = {"plot": [], "road": [], "conn": [], "after": []}
    for e in edges:
        kind = ("road" if e["is_initial_road"] == "1" else
                "conn" if e["stage"] == "connecting" else "after" if e["stage"] else "plot")
        layers[kind].append(f'<line x1="{px(e["x0"]):.1f}" y1="{py(e["y0"]):.1f}" '
                            f'x2="{px(e["x1"]):.1f}" y2="{py(e["y1"]):.1f}"/>')
    g = lambda k: f'<g class="e-{k}">{"".join(layers[k])}</g>'
    return (f'<svg viewBox="0 0 {w} {h:.0f}" role="img" aria-label="DRL road plan for Epworth">'
            f'{g("plot")}{g("after")}{g("conn")}{g("road")}</svg>'), {k: len(v) for k, v in layers.items()}


def main(run):
    run = pathlib.Path(run)
    best = next(run.glob("plans/*_ckpt-best"))
    m = json.load(open(best / "metrics.json"))
    edges = list(csv.DictReader(open(best / "plan_edges.csv")))
    summ = json.load(open(run / "results_summary.json"))
    env = json.load(open(run / "env_check.json"))
    cur = curve(run)
    svg, counts = plan_svg(edges)
    hours = sum(r["t"] for r in cur) / 3600
    nr, ad, sc = m["NR_roads_to_full_connection"], m["AD_mean_face_to_face_distance"], m["SC_total_built_road_cost"]
    paper = dict((r[0], r[1:]) for r in PAPER_HARARE)["DRL-GNN (paper)"]
    pct = lambda a, b: f"{100 * (a - b) / b:+.1f}%"

    rows = "".join(
        f'<tr><td>{html.escape(n)}</td><td>{"–" if a is None else a}</td><td>{b:.2f}</td><td>{c:.2f}</td></tr>'
        for n, a, b, c in PAPER_HARARE)
    rows += f'<tr class="ours"><td>DRL-GNN (our rerun)</td><td>{nr}</td><td>{ad:.2f}</td><td>{sc:.2f}</td></tr>'
    data = json.dumps([[r["it"], r["train"], r["eval"]] for r in cur])

    page = TEMPLATE
    for k, v in dict(
        SLUM=m["slum"], SEED=m["seed"], ITERS=f'{summ["iterations_done"]}/{summ["iterations_total"]}',
        HOURS=f"{hours:.1f}", NPROC=env["nproc"], NR=nr, AD=f"{ad:.2f}", SC=f"{sc:.2f}",
        NR_P=paper[0], AD_P=f"{paper[1]:.2f}", SC_P=f"{paper[2]:.2f}",
        NR_D=f"{nr - paper[0]:+d} road", AD_D=pct(ad, paper[1]), SC_D=pct(sc, paper[2]),
        PLACES=m["n_places"], LEFT=m["interior_parcels_left"], N_CONN=counts["conn"], N_AFTER=counts["after"],
        N_ROAD=counts["road"], N_PLOT=counts["plot"], SVG=svg, ROWS=rows, DATA=data,
        MIN_PER_IT=f"{60 * hours / max(len(cur), 1):.1f}", BEST_IT=1 + max(cur, key=lambda r: r["eval"])["it"],
    ).items():
        page = page.replace("{{" + k + "}}", str(v))
    out = run / "summary.html"
    out.write_text(page, encoding="utf-8")
    print("wrote", out)


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DRL Baseline Rerun</title>
<style>
:root{--bg:#f6f5f1;--card:#fff;--ink:#1d1f24;--muted:#61656f;--line:#e3e1da;--accent:#c2410c;--accent2:#f2a46b;
--road:#1d1f24;--plot:#c9c6bd;--good:#15803d;--chip:#f1efe8}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#15171b;--card:#1e2126;--ink:#ecebe6;--muted:#a3a7b0;
--line:#30343b;--accent:#fb8a4c;--accent2:#9a4a22;--road:#ecebe6;--plot:#4a4e56;--good:#4ade80;--chip:#272a30}}
:root[data-theme="dark"]{--bg:#15171b;--card:#1e2126;--ink:#ecebe6;--muted:#a3a7b0;--line:#30343b;--accent:#fb8a4c;
--accent2:#9a4a22;--road:#ecebe6;--plot:#4a4e56;--good:#4ade80;--chip:#272a30}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1040px;margin:0 auto;padding:40px 16px 56px}
.eyebrow{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--accent);font-weight:600}
h1{font-size:clamp(26px,4vw,38px);line-height:1.15;margin:6px 0 10px;letter-spacing:-.01em}
.lede{color:var(--muted);max-width:720px;margin:0 0 28px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:22px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px}
.kpi .label{font-size:13px;color:var(--muted)}.kpi .val{font-size:34px;font-weight:650;margin:2px 0;font-variant-numeric:tabular-nums}
.kpi .cmp{font-size:13px;color:var(--muted)}.kpi .cmp b{color:var(--ink);font-weight:600}
.grid{display:grid;grid-template-columns:1.1fr .9fr;gap:14px;margin-bottom:14px}
@media (max-width:820px){.grid{grid-template-columns:1fr}}
h2{font-size:17px;margin:0 0 4px}.sub{font-size:13px;color:var(--muted);margin:0 0 12px}
svg{display:block;width:100%;height:auto}
.e-plot line{stroke:var(--plot);stroke-width:1.2}.e-road line{stroke:var(--road);stroke-width:4;stroke-linecap:round}
.e-conn line{stroke:var(--accent);stroke-width:3.2;stroke-linecap:round}.e-after line{stroke:var(--accent2);stroke-width:2.2;stroke-linecap:round}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;color:var(--muted);margin-top:10px}
.legend i{display:inline-block;width:18px;height:4px;border-radius:2px;margin-right:6px;vertical-align:middle}
table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:7px 6px;border-bottom:1px solid var(--line)}th:first-child,td:first-child{text-align:left}
th{font-size:12px;color:var(--muted);font-weight:600;text-transform:uppercase;letter-spacing:.04em}
tr.ours td{font-weight:650;color:var(--accent);border-bottom:none}
.chart text{fill:var(--muted);font-size:11px}.chart .axis{stroke:var(--line)}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin:0;padding:0;list-style:none}
.steps li{background:var(--chip);border-radius:10px;padding:12px 14px;font-size:14px}.steps b{display:block;margin-bottom:2px}
.note{font-size:12.5px;color:var(--muted);margin-top:22px;max-width:820px}
.tag{display:inline-block;background:var(--chip);border-radius:999px;padding:2px 10px;font-size:12.5px;color:var(--muted);margin-right:6px}
</style></head><body><main>
<div class="eyebrow">Displacement-aware reblocking · R1 baseline</div>
<h1>We retrained the KDD 2023 road-planning AI, and it lands close to the paper's numbers</h1>
<p class="lede">Zheng et al. (KDD 2023) train a deep reinforcement learning (DRL) agent to plan roads that give every plot in a
settlement street access. We reran their code unchanged on the Epworth (Harare) window, so we can compare it with our
Steiner-tree planners, which also count the structures inside each road's width.</p>
<p><span class="tag">{{SLUM}} · seed {{SEED}}</span><span class="tag">{{ITERS}} iterations</span>
<span class="tag">{{HOURS}} h on free Kaggle CPU ({{NPROC}} cores)</span><span class="tag">{{LEFT}} of {{PLACES}} plots left unconnected</span></p>

<section class="kpis">
 <div class="card kpi"><div class="label">Roads until every plot is connected (NR)</div><div class="val">{{NR}}</div>
  <div class="cmp">Paper: <b>{{NR_P}}</b> · {{NR_D}}</div></div>
 <div class="card kpi"><div class="label">Average travel distance between plots (AD)</div><div class="val">{{AD}}</div>
  <div class="cmp">Paper: <b>{{AD_P}}</b> · {{AD_D}}</div></div>
 <div class="card kpi"><div class="label">Total cost of roads built (SC)</div><div class="val">{{SC}}</div>
  <div class="cmp">Paper: <b>{{SC_P}}</b> · {{SC_D}}</div></div>
</section>

<section class="grid">
 <div class="card"><h2>The AI's road plan for Epworth</h2>
  <p class="sub">Each segment is a plot boundary the AI could turn into a road.</p>{{SVG}}
  <div class="legend"><span><i style="background:var(--road)"></i>Existing road ({{N_ROAD}})</span>
  <span><i style="background:var(--accent)"></i>Built to connect every plot ({{N_CONN}})</span>
  <span><i style="background:var(--accent2)"></i>Built afterwards to shorten trips ({{N_AFTER}})</span>
  <span><i style="background:var(--plot)"></i>Left as plot boundary ({{N_PLOT}})</span></div></div>
 <div class="card"><h2>Training: reward rises, then levels off</h2>
  <p class="sub">Reward per iteration (higher is better). The plan shown is the best evaluation, at iteration {{BEST_IT}} (dot). ~{{MIN_PER_IT}} min per iteration.</p>
  <svg class="chart" id="chart" viewBox="0 0 420 260"></svg>
  <div class="legend"><span><i style="background:var(--accent)"></i>Evaluation reward</span>
  <span><i style="background:var(--plot)"></i>Training reward (average)</span></div></div>
</section>

<section class="card" style="margin-bottom:14px"><h2>Against the paper's own table (Harare)</h2>
 <p class="sub">Lower is better on all three. Paper rows from Zheng et al. 2023; last row is our rerun.</p>
 <table><thead><tr><th>Method</th><th>NR</th><th>AD</th><th>SC</th></tr></thead><tbody>{{ROWS}}</tbody></table></section>

<section class="card"><h2>What comes next</h2><ul class="steps" style="margin-top:10px">
 <li><b>Steiner planners on the same window</b>Length-only, clearance-weighted and displacement-aware, scored on the same metrics.</li>
 <li><b>Count structures in the road</b>Buildings inside a 3–6 m right-of-way, which neither the paper nor the DRL agent measures.</li>
 <li><b>Real cities</b>Bengaluru slums and Freetown: how many structures universal access puts inside the road.</li>
</ul></section>

<p class="note">One training seed. AD and SC are in the map's internal units (the paper's units), not metres.
Our AD is the mean over all plot pairs on the final network. Upstream code ran unchanged apart from four crash fixes
(no algorithm change). Geometry: Tsinghua/SDI Epworth window. Internal use only; do not publish.</p>
</main>
<script>
const D={{DATA}},el=document.getElementById('chart'),W=420,H=260,L=40,R=10,T=10,B=28;
const ys=D.flatMap(d=>[d[1],d[2]]),st=0.025,lo=Math.floor(Math.min(...ys)/st)*st,hi=Math.ceil(Math.max(...ys)/st)*st;
const x=i=>L+(W-L-R)*i/(D.length-1),y=v=>T+(H-T-B)*(hi-v)/(hi-lo);
let s='';const n=Math.round((hi-lo)/st);for(let k=0;k<=n;k++){const v=lo+st*k;s+=`<line class="axis" x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end">${v.toFixed(3)}</text>`}
[0,25,50,75,99].forEach(i=>s+=`<text x="${x(i)}" y="${H-8}" text-anchor="middle">${i+1}</text>`);
const path=c=>D.map((d,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(d[c]).toFixed(1)).join('');
s+=`<path d="${path(1)}" fill="none" stroke="var(--plot)" stroke-width="2"/><path d="${path(2)}" fill="none" stroke="var(--accent)" stroke-width="2.4"/>`;
const b=D.reduce((m,d,i)=>d[2]>D[m][2]?i:m,0);s+=`<circle cx="${x(b)}" cy="${y(D[b][2])}" r="5" fill="var(--card)" stroke="var(--accent)" stroke-width="2.5"/>`;
el.innerHTML=s;
</script></body></html>
"""

if __name__ == "__main__":
    main(sys.argv[1])
