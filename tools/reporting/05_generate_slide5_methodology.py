"""Generate a clean, high-readability 5-stage methodology diagram for PPT Slide 5.

Output:
    results/figures/ppt_slide5_methodology_readable.png
"""
from __future__ import annotations

import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT_PATH = ROOT / "results" / "figures" / "ppt_slide5_methodology_readable.png"

# RVCE-harmonized palette: crisp white canvas, navy headers, color-coded subtle fills
NAVY = "#002060"
RED = "#C00000"
SLATE = "#1e293b"
MUTED = "#475569"

STAGES = [
    {
        "num": "1",
        "title": "Prepare Maps & Filter Valid Sites",
        "line1": "Load building roofs, mapped streets & barriers in meters (UTM).",
        "line2": "Apply 4-Rule Gate to skip already-paved, empty, or grid blocks.",
        "badge_bg": "#1d4ed8",
        "card_bg": "#eff6ff",
        "card_ec": "#93c5fd",
        "tag": "Inputs & Gate",
    },
    {
        "num": "2",
        "title": "Build Open-Gap Candidate Paths",
        "line1": "Sample outer walls to trace void-space alleys (0% roof cuts).",
        "line2": "Bridge touching roofs, merge short chains & add boundary links.",
        "badge_bg": "#0f766e",
        "card_bg": "#f0fdfa",
        "card_ec": "#5eead4",
        "tag": "Geometry",
    },
    {
        "num": "3",
        "title": "Select Best Routes (HiGHS Exact Math)",
        "line1": "Connect trapped homes to real streets; lock out schools & clinics.",
        "line2": "Minimize:  η·Length  +  λ₁·Roof Loss  +  λ₂·Severe Hits  +  λ₃·Turns.",
        "badge_bg": "#002060",
        "card_bg": "#f1f5f9",
        "card_ec": "#94a3b8",
        "tag": "Two-Tier MILP",
    },
    {
        "num": "4",
        "title": "Smooth Curves & Fire-Truck Safety Check",
        "line1": "Elastic Band smooths bends while pushing roads away from walls.",
        "line2": "Audit turn radius, corner swing & 45 m dead-end limits.",
        "badge_bg": "#b45309",
        "card_bg": "#fffbeb",
        "card_ec": "#fcd34d",
        "tag": "Drivability",
    },
    {
        "num": "5",
        "title": "Export Maps & Flag Gaps for Field Check",
        "line1": "Save 4 QGIS layers (paths, smooth lane, swept zone, 4-color impact).",
        "line2": "Flag unserved doors & review points for on-site slope/drain checks.",
        "badge_bg": "#15803d",
        "card_bg": "#f0fdf4",
        "card_ec": "#86efac",
        "tag": "GIS Outputs",
    },
]


def draw_methodology_diagram(out_path: pathlib.Path = OUT_PATH) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Sized to match Slide 5 picture slot (~7.55 x 5.40 -> 1.40 aspect ratio)
    fig, ax = plt.subplots(figsize=(10.5, 7.5), dpi=300, facecolor="#ffffff")
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 7.5)
    ax.axis("off")

    # Header bar
    ax.text(
        5.25, 7.16,
        "End-to-End Methodology: From Raw Maps to Safe, Drivable Street Plans",
        ha="center", va="center", fontsize=14.2, fontweight="bold", color=NAVY,
        fontfamily="DejaVu Sans",
    )
    ax.plot([0.35, 10.15], [6.88, 6.88], color="#cbd5e1", lw=1.2)

    card_x = 0.35
    card_w = 8.45
    card_h = 1.06
    top_y = 5.64
    step_dy = 1.32

    for idx, st in enumerate(STAGES):
        y = top_y - idx * step_dy

        # Main rounded card
        card = mpatches.FancyBboxPatch(
            (card_x, y), card_w, card_h,
            boxstyle="round,pad=0.04,rounding_size=0.14",
            facecolor=st["card_bg"], edgecolor=st["card_ec"], linewidth=1.6,
            zorder=2,
        )
        ax.add_patch(card)

        # Left circular/pill step badge
        badge = mpatches.FancyBboxPatch(
            (card_x + 0.16, y + 0.21), 0.64, 0.64,
            boxstyle="round,pad=0.02,rounding_size=0.16",
            facecolor=st["badge_bg"], edgecolor="none",
            zorder=3,
        )
        ax.add_patch(badge)
        ax.text(
            card_x + 0.48, y + 0.53, st["num"],
            ha="center", va="center", fontsize=16, fontweight="bold",
            color="#ffffff", zorder=4,
        )

        # Stage title
        ax.text(
            card_x + 0.98, y + 0.80, st["title"],
            ha="left", va="center", fontsize=12.5, fontweight="bold",
            color=NAVY, zorder=4,
        )

        # Right-aligned pill tag inside card
        tag_w = 1.48
        tag_box = mpatches.FancyBboxPatch(
            (card_x + card_w - tag_w - 0.16, y + 0.67), tag_w, 0.27,
            boxstyle="round,pad=0.02,rounding_size=0.10",
            facecolor="#ffffff", edgecolor=st["card_ec"], linewidth=1.1,
            zorder=3,
        )
        ax.add_patch(tag_box)
        ax.text(
            card_x + card_w - tag_w / 2 - 0.16, y + 0.805, st["tag"],
            ha="center", va="center", fontsize=9.2, fontweight="bold",
            color=st["badge_bg"], zorder=4,
        )

        # Two crisp body lines
        ax.text(
            card_x + 0.98, y + 0.47, st["line1"],
            ha="left", va="center", fontsize=10.2, color=SLATE, zorder=4,
        )
        ax.text(
            card_x + 0.98, y + 0.21, st["line2"],
            ha="left", va="center", fontsize=10.2, color=MUTED, zorder=4,
        )

        # Downward connector arrow to next stage
        if idx < len(STAGES) - 1:
            arrow_x = card_x + 0.48
            ax.annotate(
                "",
                xy=(arrow_x, y - 0.25),
                xytext=(arrow_x, y - 0.01),
                arrowprops=dict(arrowstyle="-|>,head_width=0.30,head_length=0.28",
                                color=NAVY, lw=2.0),
                zorder=5,
            )

    # Right-side feedback / fallback callout between Stage 3 and Stage 4
    y3 = top_y - 2 * step_dy
    y4 = top_y - 3 * step_dy
    fb_x = card_x + card_w + 0.26
    fb_w = 1.18
    fb_y = y4 + 0.02
    fb_h = (y3 + card_h) - fb_y - 0.02

    fb_box = mpatches.FancyBboxPatch(
        (fb_x, fb_y), fb_w, fb_h,
        boxstyle="round,pad=0.03,rounding_size=0.14",
        facecolor="#fef2f2", edgecolor="#fca5a5", linewidth=1.4, linestyle="--",
        zorder=2,
    )
    ax.add_patch(fb_box)

    ax.text(
        fb_x + fb_w / 2, fb_y + fb_h * 0.56,
        "Safety\nFallback\n\nIf 4 m truck\nfails turns:\nswitch to\n1.5 m walk\nonly",
        ha="center", va="center", fontsize=9.2, fontweight="bold",
        color=RED, linespacing=1.22, zorder=4,
    )

    # Arrow from Stage 4 right edge -> fallback box -> back to Stage 3 right edge
    ax.annotate(
        "",
        xy=(fb_x, y4 + card_h * 0.50),
        xytext=(card_x + card_w + 0.03, y4 + card_h * 0.50),
        arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.22",
                        color=RED, lw=1.6),
        zorder=5,
    )
    ax.annotate(
        "",
        xy=(card_x + card_w + 0.03, y3 + card_h * 0.50),
        xytext=(fb_x, y3 + card_h * 0.50),
        arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.22",
                        color=RED, lw=1.6),
        zorder=5,
    )

    # Bottom caption strip
    ax.text(
        5.25, 0.12,
        "Runs in seconds per block  ·  Guarantees exact optimal routes  ·  Audited to fire-safety codes",
        ha="center", va="center", fontsize=9.8, style="italic", color=MUTED,
    )

    fig.savefig(out_path, dpi=300, bbox_inches="tight", pad_inches=0.12, facecolor="#ffffff")
    plt.close(fig)
    print(f"Saved {out_path} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    draw_methodology_diagram()
