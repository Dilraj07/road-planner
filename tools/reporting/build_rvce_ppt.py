"""Build the official RVCE-formatted 17-slide project presentation.

Rebuilds ``presentations/Reblocking_Project_Complete_Presentation.pptx`` in clean,
academic RV College of Engineering (RVCE) format matching the reference template:
- Pure white canvas (#FFFFFF), zero decorative boxes, shadow cards, or accent pills
- Official RVCE logo top-left on every slide
- Cover slide with RVCE gate banner and two dark navy (#002060) rounded Title/Theme bars
- Times New Roman typography: crimson red (#C00000) titles/subheadings, navy (#002060) body
- Standard footer on every slide: "Go, change the world" (italic bold center) + slide number
- Road-plan result slides ordered strictly before quantitative benchmark charts & bar plots
"""

from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[2]
OUT_PPT = ROOT / "presentations" / "Reblocking_Project_Complete_Presentation.pptx"

ASSETS = ROOT / "presentations" / "assets"
FIGS = ROOT / "results" / "figures"
SUBMISSION_FIGS = ROOT / "reports" / "submission_upt" / "figures"

RVCE_LOGO = ASSETS / "rvce_logo.png"
RVCE_GATE = ASSETS / "rvce_gate_banner.png"
SDG11_LOGO = ASSETS / "sdg11_logo.jpg"

# Exact RVCE palette sampled from reference templates
WHITE = RGBColor(255, 255, 255)
RVCE_NAVY = RGBColor(0, 32, 96)       # #002060
RVCE_RED = RGBColor(192, 0, 0)        # #C00000
COVER_RED = RGBColor(225, 11, 21)     # #E10B15
ROW_ALT = RGBColor(244, 246, 250)     # #F4F6FA subtle alternating table fill
RULE_GRAY = RGBColor(195, 204, 218)   # #C3CCDA subtle divider line
MUTED_NAVY = RGBColor(35, 62, 118)

FONT_FAMILY = "Times New Roman"
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


def set_slide_white_bg(slide) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = WHITE


def add_rvce_chrome(slide, slide_num: int, title_text: str | None = None) -> None:
    """Add RVCE logo top-left, optional centered red title, and standard bottom footer."""
    set_slide_white_bg(slide)

    # Top-left RVCE logo (fixed size and coordinates across all slides)
    slide.shapes.add_picture(
        str(RVCE_LOGO),
        Inches(0.14),
        Inches(0.09),
        width=Inches(2.14),
        height=Inches(0.92),
    )

    if title_text:
        t_left = 2.38 if slide_num == 17 else 2.36
        t_width = 8.62 if slide_num == 17 else 10.50
        tb = slide.shapes.add_textbox(
            Inches(t_left), Inches(0.16), Inches(t_width), Inches(0.80)
        )
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = title_text
        r.font.name = FONT_FAMILY
        r.font.size = Pt(22.5 if len(title_text) > 54 else 24.5)
        r.font.bold = True
        r.font.color.rgb = RVCE_RED

    # Footer center: "Go, change the world"
    f_center = slide.shapes.add_textbox(
        Inches(4.667), Inches(7.06), Inches(4.00), Inches(0.32)
    )
    tf_c = f_center.text_frame
    tf_c.margin_left = tf_c.margin_right = tf_c.margin_top = tf_c.margin_bottom = 0
    pc = tf_c.paragraphs[0]
    pc.alignment = PP_ALIGN.CENTER
    rc = pc.add_run()
    rc.text = "Go, change the world"
    rc.font.name = FONT_FAMILY
    rc.font.size = Pt(11)
    rc.font.bold = True
    rc.font.italic = True
    rc.font.color.rgb = RVCE_NAVY

    # Footer right: "1" on Slide 1, "Slide No. X" on Slides 2..17
    f_right = slide.shapes.add_textbox(
        Inches(11.15), Inches(7.06), Inches(1.94), Inches(0.32)
    )
    tf_r = f_right.text_frame
    tf_r.margin_left = tf_r.margin_right = tf_r.margin_top = tf_r.margin_bottom = 0
    pr = tf_r.paragraphs[0]
    pr.alignment = PP_ALIGN.RIGHT
    rr = pr.add_run()
    rr.text = "1" if slide_num == 1 else f"Slide No. {slide_num}"
    rr.font.name = FONT_FAMILY
    rr.font.size = Pt(11)
    rr.font.bold = True
    rr.font.color.rgb = RVCE_NAVY


def add_subheading(
    slide,
    left: float,
    top: float,
    width: float,
    text: str,
    size_pt: float = 16,
    height: float = 0.34,
):
    tb = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    r = p.add_run()
    r.text = text
    r.font.name = FONT_FAMILY
    r.font.size = Pt(size_pt)
    r.font.bold = True
    r.font.color.rgb = RVCE_RED
    return tb


def add_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    items: list[tuple[str, str]],
    size_pt: float = 13.5,
    space_after_pt: float = 5,
    line_spacing: float = 1.12,
):
    """Add clean typographic bullets (• Bold lead-in: regular body) in RVCE navy."""
    tb = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0

    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(space_after_pt)
        p.line_spacing = line_spacing

        r_bul = p.add_run()
        r_bul.text = "• "
        r_bul.font.name = FONT_FAMILY
        r_bul.font.size = Pt(size_pt)
        r_bul.font.bold = True
        r_bul.font.color.rgb = RVCE_NAVY

        if lead:
            r_lead = p.add_run()
            r_lead.text = lead + (" " if body else "")
            r_lead.font.name = FONT_FAMILY
            r_lead.font.size = Pt(size_pt)
            r_lead.font.bold = True
            r_lead.font.color.rgb = RVCE_NAVY

        if body:
            r_body = p.add_run()
            r_body.text = body
            r_body.font.name = FONT_FAMILY
            r_body.font.size = Pt(size_pt)
            r_body.font.bold = False
            r_body.font.color.rgb = RVCE_NAVY
    return tb


def add_paragraph_text(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    lead: str,
    body: str,
    size_pt: float = 13.5,
    align=PP_ALIGN.LEFT,
    lead_color: RGBColor = RVCE_RED,
    body_color: RGBColor = RVCE_NAVY,
    italic_body: bool = False,
):
    tb = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = 1.15
    if lead:
        r1 = p.add_run()
        r1.text = lead + (" " if body else "")
        r1.font.name = FONT_FAMILY
        r1.font.size = Pt(size_pt)
        r1.font.bold = True
        r1.font.color.rgb = lead_color
    if body:
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT_FAMILY
        r2.font.size = Pt(size_pt)
        r2.font.italic = italic_body
        r2.font.color.rgb = body_color
    return tb


def add_rule(slide, left: float, top: float, width: float, color: RGBColor = RULE_GRAY):
    line = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Pt(0.75)
    )
    line.shadow.inherit = False
    line.fill.solid()
    line.fill.fore_color.rgb = color
    line.line.fill.background()
    spPr = line._element.spPr
    if spPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}effectLst") is None:
        spPr.append(parse_xml(f'<a:effectLst {nsdecls("a")}/>'))
    return line


def add_picture_fit(
    slide,
    img_path: Path,
    left: float,
    top: float,
    max_width: float,
    max_height: float,
    center_x: bool = True,
    center_y: bool = False,
):
    """Place picture preserving exact native aspect ratio inside bounding box."""
    with Image.open(img_path) as im:
        pw, ph = im.size
    aspect = pw / ph
    box_aspect = max_width / max_height
    if aspect >= box_aspect:
        w = max_width
        h = w / aspect
    else:
        h = max_height
        w = h * aspect
    x = left + (max_width - w) / 2.0 if center_x else left
    y = top + (max_height - h) / 2.0 if center_y else top
    return slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), Inches(w), Inches(h))


def set_cell_borders(cell, border_hex: str = "C3CCDA", width_emu: int = 6350) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("lnL", "lnR", "lnT", "lnB"):
        existing = tcPr.find(f"{{http://schemas.openxmlformats.org/drawingml/2006/main}}{tag}")
        if existing is not None:
            tcPr.remove(existing)
        ln = parse_xml(
            f'<a:{tag} {nsdecls("a")} w="{width_emu}" cap="flat" cmpd="sng" algn="ctr">'
            f'<a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill>'
            f"</a:{tag}>"
        )
        tcPr.append(ln)


def add_rvce_table(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    rows_data: list[list[str]],
    col_widths_frac: list[float] | None = None,
    font_pt: float = 11,
    header_pt: float | None = None,
    center_cols: set[int] | None = None,
):
    n_rows = len(rows_data)
    n_cols = len(rows_data[0])
    shape = slide.shapes.add_table(
        n_rows, n_cols, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    table = shape.table
    # Disable PowerPoint's default blue banding style so custom fills apply cleanly
    tblPr = table._tbl.tblPr
    for style_id in list(tblPr):
        if style_id.tag.endswith("tableStyleId"):
            tblPr.remove(style_id)

    if col_widths_frac:
        total = sum(col_widths_frac)
        for j, frac in enumerate(col_widths_frac):
            table.columns[j].width = Inches(width * frac / total)
    else:
        for j in range(n_cols):
            table.columns[j].width = Inches(width / n_cols)

    hdr_pt = header_pt if header_pt is not None else font_pt
    centered = center_cols or set()

    for r_idx, row in enumerate(rows_data):
        is_hdr = r_idx == 0
        for c_idx, val in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.04)
            cell.margin_bottom = Inches(0.04)

            cell.fill.solid()
            if is_hdr:
                cell.fill.fore_color.rgb = RVCE_NAVY
            elif r_idx % 2 == 1:
                cell.fill.fore_color.rgb = WHITE
            else:
                cell.fill.fore_color.rgb = ROW_ALT

            set_cell_borders(cell, "B8C4D8" if not is_hdr else "002060")

            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if (is_hdr or c_idx in centered) else PP_ALIGN.LEFT
            run = p.add_run()
            run.text = val
            run.font.name = FONT_FAMILY
            run.font.size = Pt(hdr_pt if is_hdr else font_pt)
            run.font.bold = is_hdr or (c_idx == 0)
            run.font.color.rgb = WHITE if is_hdr else RVCE_NAVY
    return shape


# ---------------------------------------------------------------------------
# Slide Builders (1 to 17)
# ---------------------------------------------------------------------------

def build_slide_01(prs: Presentation) -> None:
    """RVCE Cover Slide matching uploaded reference cover layout."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 1, title_text=None)

    # Clean top-right academic identifier beside the RVCE logo
    tb_meta = slide.shapes.add_textbox(
        Inches(6.20), Inches(0.24), Inches(6.70), Inches(0.62)
    )
    tf_m = tb_meta.text_frame
    tf_m.word_wrap = True
    pm1 = tf_m.paragraphs[0]
    pm1.alignment = PP_ALIGN.RIGHT
    rm1 = pm1.add_run()
    rm1.text = "Department of Computer Science & Engineering (AI & ML)"
    rm1.font.name = FONT_FAMILY
    rm1.font.size = Pt(14)
    rm1.font.bold = True
    rm1.font.color.rgb = RVCE_NAVY

    pm2 = tf_m.add_paragraph()
    pm2.alignment = PP_ALIGN.RIGHT
    rm2 = pm2.add_run()
    rm2.text = "ELSEM5 Project Presentation"
    rm2.font.name = FONT_FAMILY
    rm2.font.size = Pt(12.5)
    rm2.font.italic = True
    rm2.font.color.rgb = RVCE_RED

    # RVCE Campus Gate Banner Photo (exact aspect 951:256 = 3.715)
    add_picture_fit(
        slide,
        RVCE_GATE,
        left=0.40,
        top=1.10,
        max_width=12.53,
        max_height=3.37,
        center_x=True,
        center_y=True,
    )

    # Rounded Bar 1 — Title
    bar1 = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(0.40),
        Inches(4.56),
        Inches(12.53),
        Inches(1.12),
    )
    bar1.adjustments[0] = 0.16
    bar1.fill.solid()
    bar1.fill.fore_color.rgb = RVCE_NAVY
    bar1.line.fill.background()

    tf1 = bar1.text_frame
    tf1.word_wrap = True
    tf1.vertical_anchor = MSO_ANCHOR.MIDDLE
    p1 = tf1.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = "What Does a Street Cost? Safer, Drivable Street Planning for Informal Settlements"
    r1.font.name = FONT_FAMILY
    r1.font.size = Pt(23)
    r1.font.bold = True
    r1.font.color.rgb = COVER_RED

    # Rounded Bar 2 — Theme
    bar2 = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(0.40),
        Inches(5.80),
        Inches(12.53),
        Inches(1.06),
    )
    bar2.adjustments[0] = 0.16
    bar2.fill.solid()
    bar2.fill.fore_color.rgb = RVCE_NAVY
    bar2.line.fill.background()

    tf2 = bar2.text_frame
    tf2.word_wrap = True
    tf2.vertical_anchor = MSO_ANCHOR.MIDDLE
    p2 = tf2.paragraphs[0]
    p2.alignment = PP_ALIGN.CENTER
    p2.space_after = Pt(4)
    r2 = p2.add_run()
    r2.text = "Theme: Displacement-Aware Reblocking & Emergency Access (Aligned with UN SDG 11)"
    r2.font.name = FONT_FAMILY
    r2.font.size = Pt(19)
    r2.font.bold = True
    r2.font.color.rgb = COVER_RED

    p2b = tf2.add_paragraph()
    p2b.alignment = PP_ALIGN.CENTER
    r2b = p2b.add_run()
    r2b.text = "Validated Across 5 Countries: Bengaluru · Freetown · Dar es Salaam · Cape Town · Barpak (Nepal)"
    r2b.font.name = FONT_FAMILY
    r2b.font.size = Pt(13)
    r2b.font.bold = False
    r2b.font.color.rgb = RGBColor(232, 238, 248)


def build_slide_02(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 2, "Why Crowded Neighborhoods Need Better Street Planning")

    add_subheading(slide, 0.55, 1.18, 6.60, "The Real-World Problem", 16.5)
    add_bullets(
        slide,
        0.55,
        1.54,
        6.60,
        1.82,
        [
            ("Over 1 Billion People Affected:", "Many neighborhoods grew without planned streets or lanes."),
            ("Trapped Interior Homes:", "Houses sit deep inside blocks where fire trucks, ambulances, and water pipes cannot reach."),
            ("A Hard Trade-Off:", "Wide roads let trucks enter, but widening lanes in crowded areas can demolish homes."),
        ],
        size_pt=13.5,
        space_after_pt=4,
    )

    add_subheading(slide, 0.55, 3.42, 6.60, "Why Older Automated Tools Fail", 16.5)
    add_bullets(
        slide,
        0.55,
        3.78,
        6.60,
        2.32,
        [
            ("1. Cutting Through Roofs:", "Old methods draw paths halfway between house centers, slicing straight across large roofs."),
            ("2. Ignoring Real Width:", "Drawing thin lines on screen hides how many homes a real 4 m or 6 m road actually hits."),
            ("3. Undrivable Sharp Turns:", "Computer paths often have zigzag corners a fire truck cannot physically turn around."),
            ("4. Fake Street Connections:", "Assuming every block border is a paved road hides dead ends and blocked entries."),
        ],
        size_pt=13.5,
        space_after_pt=4,
    )

    add_rule(slide, 0.55, 6.14, 6.60)
    add_paragraph_text(
        slide,
        0.55,
        6.22,
        6.60,
        0.72,
        "Core Research Question:",
        "At a chosen road width, how many homes are affected, how much damage can smart routing avoid, and can emergency vehicles safely drive the planned roads?",
        size_pt=13,
    )

    add_picture_fit(
        slide,
        FIGS / "ppt_slide2_barpak_rural_4panel.png",
        left=7.38,
        top=1.14,
        max_width=5.40,
        max_height=5.48,
        center_x=True,
        center_y=False,
    )
    add_paragraph_text(
        slide,
        7.38,
        6.66,
        5.40,
        0.32,
        "",
        "Barpak, Nepal check: open-gap paths connect all 40 isolated homes with zero roof cuts.",
        size_pt=10.5,
        align=PP_ALIGN.CENTER,
        italic_body=True,
    )


def build_slide_03(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 3, "Supporting UN Goal 11: Safe, Inclusive Cities")

    slide.shapes.add_picture(
        str(SDG11_LOGO), Inches(0.55), Inches(1.18), Inches(1.08), Inches(1.08)
    )
    add_subheading(
        slide,
        1.82,
        1.18,
        10.95,
        "UN Sustainable Development Goal 11 — Safe, Resilient, and Inclusive Neighborhoods",
        16,
    )
    add_paragraph_text(
        slide,
        1.82,
        1.56,
        10.95,
        0.70,
        "",
        "This project turns SDG 11 into clear, practical planning maps: helping cities bring emergency and utility access to informal neighborhoods while protecting families from eviction and keeping community landmarks safe.",
        size_pt=13.5,
    )

    add_rule(slide, 0.55, 2.38, 12.23)

    cols = [
        (
            0.55,
            "SDG 11.1 · Safer Upgrading",
            [
                ("Fair Impact Scoring:", "Separates small front-porch trims from severe home demolitions."),
                ("Protects More Homes:", "Two-tier streets cut lost home space by about 30% compared with wide flat roads."),
            ],
        ),
        (
            4.72,
            "SDG 11.2 · Emergency Reach",
            [
                ("Fire-Hose Reach:", "Aims to bring emergency trucks within 45 m of homes wherever streets allow."),
                ("Drivable Roads:", "Checks every curve, street entry, and dead end before anything is built."),
            ],
        ),
        (
            8.89,
            "SDG 11.3 · Community Co-Design",
            [
                ("Protects Key Landmarks:", "Can lock out schools, clinics, and places of worship from road cuts."),
                ("Ready for Site Visits:", "Exports clean QGIS maps so residents and engineers can verify plans on the ground."),
            ],
        ),
    ]
    for cx, hdr, bullets in cols:
        add_subheading(slide, cx, 2.48, 3.90, hdr, 15)
        add_bullets(slide, cx, 2.84, 3.90, 1.50, bullets, size_pt=12.5, space_after_pt=4)

    add_subheading(
        slide, 0.55, 4.40, 12.23, "Real Fire & Building Rules Built Into Our Tool", 15
    )
    add_rvce_table(
        slide,
        0.55,
        4.74,
        12.23,
        2.12,
        [
            ["Vehicle Type", "Published Standard", "Road Width", "Min Turn Radius", "Max Dead-End", "How We Use It"],
            ["Mini Fire Tender", "Cape Town Fire By-law", "4.0 m", "5.5 m", "45 m (IFC)", "Main emergency spine in dense settlements"],
            ["Heavy Fire Engine", "Indian National Building Code", "6.0 m", "9.0 m", "45 m (IFC)", "Tests how wide roads increase demolition"],
            ["Compact Ambulance", "Narrow-Lane Vehicle Profile", "3.0 m", "4.0 m", "45 m", "Checks if smaller emergency vans can fit"],
            ["Walking / Utility Lane", "Two-Tier Last-Mile Standard", "1.5 m", "N/A", "Open path", "Connects remaining homes to the main spine"],
        ],
        col_widths_frac=[1.5, 1.85, 0.9, 1.05, 1.05, 2.55],
        font_pt=11,
        center_cols={2, 3, 4},
    )


def build_slide_04(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 4, "Six Ideas That Make Automated Street Planning Practical")

    left_items = [
        (
            1.20,
            "1. Paths Follow Open Gaps",
            [
                ("How It Works:", "Builds paths from building walls so lines stay in open alleys instead of house centers."),
                ("Why It Matters:", "Zero roof cuts in open space, compared with 64% roof cuts in older center-based methods."),
            ],
        ),
        (
            2.96,
            "2. Exact Math Beats Slow AI",
            [
                ("How It Works:", "Tests published Deep RL directly against exact shortest-path optimization."),
                ("Why It Matters:", "Finds proven best routes in seconds instead of hours of AI training."),
            ],
        ),
        (
            4.72,
            "3. Realistic 4-Level Impact",
            [
                ("How It Works:", "Measures exact shared overlap with each building rather than simple yes/no hits."),
                ("Why It Matters:", "Helps planners separate minor porch trims from severe home demolitions."),
            ],
        ),
    ]
    right_items = [
        (
            1.20,
            "4. Smooth, Truck-Safe Curves",
            [
                ("How It Works:", "Smooths sharp corners while pushing curves away from walls, then checks turn radii."),
                ("Why It Matters:", "Prevents corner collisions and rejects roads a fire truck cannot safely drive."),
            ],
        ),
        (
            2.96,
            "5. Honest Site Filtering",
            [
                ("How It Works:", "Four clear rules remove already-paved blocks, empty lots, and blurry satellite shapes."),
                ("Why It Matters:", "Narrows 509 mapped Bengaluru polygons down to 91 true high-need blocks."),
            ],
        ),
        (
            4.72,
            "6. Two-Tier Streets & Fallbacks",
            [
                ("How It Works:", "Pairs a 4 m truck spine with 1.5 m walking lanes, starting from real city streets."),
                ("Why It Matters:", "Cuts wide truck paving by ~37% and switches to walking paths if trucks cannot fit."),
            ],
        ),
    ]

    for y, title, bullets in left_items:
        add_subheading(slide, 0.55, y, 5.85, title, 15.5)
        add_bullets(slide, 0.55, y + 0.34, 5.85, 1.32, bullets, size_pt=13, space_after_pt=4)

    for y, title, bullets in right_items:
        add_subheading(slide, 6.90, y, 5.85, title, 15.5)
        add_bullets(slide, 6.90, y + 0.34, 5.85, 1.32, bullets, size_pt=13, space_after_pt=4)

    add_rule(slide, 0.55, 6.42, 12.23)
    add_paragraph_text(
        slide,
        0.55,
        6.50,
        12.23,
        0.42,
        "Overall Impact:",
        "Tested across 5 countries  ·  Smart detours spare ~1,700 Bengaluru homes (+3.5% road)  ·  6 m roads multiply severe loss 5–7× vs. 4 m.",
        size_pt=13,
        align=PP_ALIGN.CENTER,
    )


def build_slide_05(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 5, "How Our Planner Works: From Raw Maps to Safe Plans")

    add_picture_fit(
        slide,
        SUBMISSION_FIGS / "07_detailed_planner_architecture.png",
        left=0.55,
        top=1.24,
        max_width=7.55,
        max_height=5.40,
        center_x=True,
        center_y=True,
    )

    add_subheading(slide, 8.35, 1.28, 4.43, "Five Simple Stages", 17)
    add_bullets(
        slide,
        8.35,
        1.70,
        4.43,
        5.00,
        [
            ("1. Prepare & Filter Sites:", "Load building roofs and streets in meters, then skip blocks that do not need reblocking."),
            ("2. Find Open-Gap Paths:", "Trace safe candidate paths through open alleys between building walls."),
            ("3. Pick Best Roads:", "Use exact math to connect homes to real streets with minimal road length and home loss."),
            ("4. Smooth & Check Turns:", "Smooth jagged bends and check fire-truck turning space, road swing, and dead ends."),
            ("5. Export for Field Check:", "Save clear QGIS maps and flag any remaining unserved homes for ground survey."),
        ],
        size_pt=13.5,
        space_after_pt=8,
        line_spacing=1.18,
    )


def build_slide_06(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 6, "What Maps We Use & How We Filter Valid Blocks")

    add_subheading(slide, 0.55, 1.18, 5.75, "Map Inputs & GIS Outputs", 15.5)
    add_bullets(
        slide,
        0.55,
        1.52,
        5.75,
        2.50,
        [
            ("Starting Maps:", "Building roof outlines from satellite data, city streets, narrow alleys, and block borders."),
            ("Optional Local Rules:", "Planners can add permitted work zones, protected drains or walls, and real front-door locations."),
            ("Exact Meter Units:", "Converts every city into local meter coordinates so road widths and turns are accurate."),
            ("Clean Map Exports:", "Outputs 4 QGIS layers (candidate paths, smooth lanes, truck swept zone, 4-color impact) plus a scorecard."),
        ],
        size_pt=12.5,
        space_after_pt=4,
    )

    add_subheading(
        slide, 0.55, 4.02, 5.75, "Filtering Out Blocks That Don't Need Reblocking", 15.5
    )
    add_bullets(
        slide,
        0.55,
        4.36,
        5.75,
        2.55,
        [
            ("How Deep Are Homes?", "Counts how many plots sit deep inside a block without direct street access."),
            ("Rule 1 — Skip Paved Areas:", "Removes blocks that already have an internal street grid."),
            ("Rule 2 — Needs Real Access Gap:", "Keeps blocks with 20+ buildings and deeply trapped interior homes."),
            ("Rules 3 & 4 — Clean Layouts Only:", "Rejects merged satellite blobs, empty lots, and regular grid neighborhoods."),
        ],
        size_pt=12.5,
        space_after_pt=4,
    )

    add_picture_fit(
        slide,
        FIGS / "ppt_slide6_screening_funnel.png",
        left=6.55,
        top=1.22,
        max_width=6.23,
        max_height=3.80,
        center_x=True,
        center_y=False,
    )

    add_rule(slide, 6.55, 5.14, 6.23)
    add_subheading(slide, 6.55, 5.24, 6.23, "Why Filtering Matters", 15)
    add_paragraph_text(
        slide,
        6.55,
        5.58,
        6.23,
        1.20,
        "",
        "Raw city slum maps include empty lots and already-paved lanes. Screening narrows 509 Bengaluru blocks down to 91 true high-need neighborhoods before planning begins.",
        size_pt=13.5,
    )


def build_slide_07(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 7, "Step 2: Turning Building Maps Into Safe Gap Paths")

    add_picture_fit(
        slide,
        SUBMISSION_FIGS / "08_graph_construction_detail.png",
        left=1.16,
        top=1.16,
        max_width=11.00,
        max_height=3.48,
        center_x=True,
        center_y=True,
    )

    add_rule(slide, 0.55, 4.74, 12.23)

    cols = [
        (
            0.55,
            "1. Trace Building Walls",
            [
                ("Keep Every Corner:", "Places guide points along outer walls and corners instead of one dot at the center."),
                ("Handle Different House Sizes:", "Adds extra points on long walls so paths between big and small houses stay in open gaps."),
            ],
        ),
        (
            4.72,
            "2. Clean Up & Bridge Gaps",
            [
                ("Remove Internal Spurs:", "Deletes messy lines formed along the same wall and any line that crosses a roof."),
                ("Bridge Packed Roofs:", "Where touching houses block off a courtyard, adds short bridges so no pocket is cut off."),
            ],
        ),
        (
            8.89,
            "3. Simplify & Connect Homes",
            [
                ("Merge Straight Pieces:", "Combines tiny segments into clean lines, making the optimizer much faster."),
                ("Link Homes & Borders:", "Connects each house to nearby paths; hybrid mode adds parcel borders where open gaps end."),
            ],
        ),
    ]
    for cx, hdr, bullets in cols:
        add_subheading(slide, cx, 4.86, 3.90, hdr, 15)
        add_bullets(slide, cx, 5.22, 3.90, 1.70, bullets, size_pt=12.5, space_after_pt=4)


def build_slide_08(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 8, "Step 3: Picking Roads & Scoring Building Impact")

    add_picture_fit(
        slide,
        FIGS / "ppt_slide8_twotier_diagram.png",
        left=0.55,
        top=1.22,
        max_width=6.80,
        max_height=4.30,
        center_x=True,
        center_y=True,
    )

    add_rule(slide, 0.55, 5.62, 6.80)
    add_paragraph_text(
        slide,
        0.55,
        5.72,
        6.80,
        1.10,
        "Smart Road Placement:",
        "Tests centered, left-shifted, and right-shifted road edges so a lane can hug the open side of an alley instead of hitting houses on both sides.",
        size_pt=13.5,
    )

    add_subheading(slide, 7.62, 1.24, 5.16, "How the Optimizer Decides", 16)
    add_bullets(
        slide,
        7.62,
        1.60,
        5.16,
        2.50,
        [
            ("Starts From Real Streets:", "Roads must connect to mapped city streets, including real entry lengths and conflicts."),
            ("Finds the Best Balance:", "Uses exact optimization to minimize road length, lost floor area, severe hits, and sharp turns."),
            ("Follows Hard Limits:", "Can lock out schools or temples, cap severe hits at zero, and prefer existing alleys."),
        ],
        size_pt=13.5,
        space_after_pt=6,
    )

    add_subheading(slide, 7.62, 4.18, 5.16, "4-Level Building Impact Scale", 16)
    add_bullets(
        slide,
        7.62,
        4.54,
        5.16,
        2.30,
        [
            ("1. Untouched:", "0% overlap with the road."),
            ("2. Porch / Facade Trim:", "Under 20% overlap (minor front clip)."),
            ("3. Partial Remodel:", "20% to 50% overlap."),
            ("4. Severe Demolition:", "50%+ overlap, or too little living space left."),
        ],
        size_pt=13.5,
        space_after_pt=5,
    )


def build_slide_09(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 9, "Step 4: Smoothing Curves & Fire-Truck Safety Checks")

    add_picture_fit(
        slide,
        FIGS / "ppt_slide9_safety_flowchart.png",
        left=0.55,
        top=1.22,
        max_width=6.05,
        max_height=4.30,
        center_x=True,
        center_y=True,
    )

    add_rule(slide, 0.55, 5.62, 6.05)
    add_paragraph_text(
        slide,
        0.55,
        5.72,
        6.05,
        1.10,
        "Optional Walking Shortcuts:",
        "After solving, the planner can add short walking links (up to 20 m total) to shorten daily walking trips without hitting extra homes.",
        size_pt=13.5,
    )

    add_picture_fit(
        slide,
        SUBMISSION_FIGS / "05_controlled_vehicle_turn.png",
        left=6.88,
        top=1.20,
        max_width=5.90,
        max_height=2.98,
        center_x=True,
        center_y=True,
    )

    add_subheading(slide, 6.88, 4.30, 5.90, "Why Curve & Turn Checks Are Essential", 15.5)
    add_bullets(
        slide,
        6.88,
        4.66,
        5.90,
        2.25,
        [
            ("Wall-Safe Smoothing:", "Simple corner-cutting pulls curves into houses; our Elastic Band pushes curves away from walls."),
            ("Real Truck Turning Space:", "Sharp bends need extra inner road width for rear wheels—we widen bends and re-check building hits."),
            ("Helps Field Teams:", "Marks exact tight corners so engineers can check slopes, drains, and overhead wires on site."),
        ],
        size_pt=12.5,
        space_after_pt=4,
    )


def build_slide_10(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 10, "Geometry Check: Open-Gap Paths vs. Center-Based Paths")

    add_picture_fit(
        slide,
        FIGS / "ppt_slide10_geometry_proof.png",
        left=1.65,
        top=1.18,
        max_width=10.00,
        max_height=3.45,
        center_x=True,
        center_y=True,
    )

    add_rule(slide, 0.55, 4.72, 12.23)

    add_subheading(slide, 0.55, 4.84, 5.90, "Controlled Test (Big House Next to Small Shack)", 15.5)
    add_bullets(
        slide,
        0.55,
        5.20,
        5.90,
        1.75,
        [
            ("Old Center Method:", "Most candidate lines (64%) slice straight across roofs and hit buildings at 4 m width."),
            ("Our Wall Method:", "Zero open-space roof cuts, wide alley clearance, and smooth drivable turns."),
            ("Automated Unit Tests:", "Automated geometry and drivability tests check every rule in seconds."),
        ],
        size_pt=13,
        space_after_pt=4,
    )

    add_subheading(slide, 6.88, 4.84, 5.90, "64-Building GIS Demo (4 m Mini Fire Tender)", 15.5)
    add_bullets(
        slide,
        6.88,
        5.20,
        5.90,
        1.75,
        [
            ("Clean Map Exports:", "Generates a clean open-gap network and exports all 4 standardized QGIS map layers."),
            ("Passes Turn Rules:", "Over 94% of bends meet the 5.5 m turn radius, with zero long dead ends."),
            ("Minimal Impact:", "Zero severe demolitions, 60 of 64 homes untouched, and 4 minor porch clips."),
        ],
        size_pt=13,
        space_after_pt=4,
    )


def build_slide_11(prs: Presentation) -> None:
    """Results 1 (BEFORE charts): Barpak, Nepal rural road plan."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 11, "Rural Access Success: Barpak, Nepal (55 Village Homes)")

    add_picture_fit(
        slide,
        FIGS / "ppt_slide1_barpak_rural.png",
        left=0.55,
        top=1.18,
        max_width=4.60,
        max_height=5.65,
        center_x=True,
        center_y=True,
    )

    add_subheading(slide, 5.45, 1.24, 7.33, "Barpak Village Outcomes", 16.5)
    add_bullets(
        slide,
        5.45,
        1.62,
        7.33,
        2.35,
        [
            ("100% Village Access:", "Connects all 40 isolated homes so every home in the 55-house cluster has street reach."),
            ("Zero Roof Damage:", "Paths weave through open gaps between village houses with 0.0 m² overlap and zero demolitions."),
            ("Honest Truck Check:", "Rejects unsafe 4 m truck routes on tight bends and connects cleanly to the mountain road."),
        ],
        size_pt=14,
        space_after_pt=6,
    )

    add_rvce_table(
        slide,
        5.45,
        4.12,
        7.33,
        2.58,
        [
            ["Barpak Scenario", "Walk / Truck Path", "Unserved Homes"],
            ["Before (Mountain Road Only)", "0 m / 0 m", "40 / 55"],
            ["Open-Gap 1.5 m Plan", "343 m / 0 m", "0 / 55"],
            ["Hybrid + Shortcuts Plan", "566 m / 0 m", "0 / 55"],
            ["Building Roof Overlap", "0.0 m²", "0 hits"],
        ],
        col_widths_frac=[3.2, 2.1, 1.8],
        font_pt=12.5,
        center_cols={1, 2},
    )


def build_slide_12(prs: Presentation) -> None:
    """Results 2 (BEFORE charts): Bengaluru real-street checks."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 12, "Testing Against Real Streets: Sri Ram Nagar & JCW Nagar")

    add_picture_fit(
        slide,
        SUBMISSION_FIGS / "01_bengaluru_layout_comparison.png",
        left=0.55,
        top=1.22,
        max_width=7.10,
        max_height=3.80,
        center_x=True,
        center_y=True,
    )

    add_subheading(slide, 0.55, 5.12, 7.10, "What Real-Street Screening Reveals", 15.5)
    add_bullets(
        slide,
        0.55,
        5.46,
        7.10,
        1.55,
        [
            ("Old Border Assumption Too Optimistic:", "Pretending block borders are paved streets hides bad entries and unserved homes."),
            ("Truck Check Catches Unsafe Turns:", "In both sites, 4 m truck paths fail tight bends, entry turns, or dead-end limits."),
            ("Honest Walking Fallback:", "Drops unsafe truck lanes, builds clean 1.5 m walking paths, and flags remaining gaps."),
        ],
        size_pt=12.5,
        space_after_pt=3,
    )

    add_subheading(slide, 7.85, 1.24, 4.93, "Before vs. After Real-Street Check", 15.5)
    add_rvce_table(
        slide,
        7.85,
        1.64,
        4.93,
        4.95,
        [
            ["Site & Scenario", "Truck / Walk", "Unserved"],
            ["Sri Ram · Old border assumption", "87 m / 69 m", "0 / 45"],
            ["Sri Ram · Real street + screen", "0 m / 181 m", "2 / 45"],
            ["Sri Ram · Zero-overlap walk", "0 m / 161 m", "11 / 45"],
            ["JCW · Old border assumption", "68 m / 264 m", "0 / 126"],
            ["JCW · Real street + screen", "0 m / 380 m", "15 / 126"],
            ["JCW · Zero-overlap walk", "0 m / 225 m", "55 / 126"],
        ],
        col_widths_frac=[2.7, 1.35, 1.05],
        font_pt=11.5,
        center_cols={1, 2},
    )


def build_slide_13(prs: Presentation) -> None:
    """Results 3 (BEFORE charts): Mshini Wam & Barpak side-by-side road plan checks."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 13, "Real-World Checks: Mshini Wam (Cape Town) & Barpak (Nepal)")

    add_picture_fit(
        slide,
        ROOT / "reports" / "site_screen" / "mshini_wam" / "mshini_wam_pilot_comparison.png",
        left=0.70,
        top=1.16,
        max_width=5.40,
        max_height=4.15,
        center_x=True,
        center_y=True,
    )
    add_picture_fit(
        slide,
        ROOT / "reports" / "barpak_rural_test" / "barpak_planner_comparison.png",
        left=7.22,
        top=1.16,
        max_width=5.40,
        max_height=4.15,
        center_x=True,
        center_y=True,
    )

    add_rule(slide, 0.55, 5.38, 12.23)

    add_subheading(
        slide, 0.55, 5.48, 5.90, "Mshini Wam (2011 vs. 2013 Aerial Photos, 57 Roofs)", 15
    )
    add_bullets(
        slide,
        0.55,
        5.82,
        5.90,
        1.15,
        [
            ("Why Truck Spines Were Rejected:", "Both 4 m and 3 m truck routes hit roofs and failed turn and dead-end safety checks."),
            ("Walking Plan Worked:", "363 m of 1.5 m walking lanes served all 56 reachable buildings with zero severe loss."),
        ],
        size_pt=12.5,
        space_after_pt=3,
    )

    add_subheading(
        slide, 6.88, 5.48, 5.90, "Barpak, Nepal (Rural Cluster, 55 Homes)", 15
    )
    add_bullets(
        slide,
        6.88,
        5.82,
        5.90,
        1.15,
        [
            ("All 40 Isolated Homes Connected:", "Both gap-only paths (343 m) and hybrid walking shortcuts (566 m) connected all 40 unserved homes cleanly."),
            ("Safe Rural Fallback:", "Zero roof hits while rejecting unsafe 4 m truck bends on steep village alleys."),
        ],
        size_pt=12.5,
        space_after_pt=3,
    )


def build_slide_14(prs: Presentation) -> None:
    """Results 4 (Quantitative Charts AFTER Road Plans): R1 Exact Math vs Deep RL."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 14, "Head-to-Head Test: Exact Math vs. Deep RL")

    add_picture_fit(
        slide,
        FIGS / "ppt_slide11_r1_benchmark_bars.png",
        left=0.55,
        top=1.18,
        max_width=7.10,
        max_height=2.72,
        center_x=True,
        center_y=True,
    )

    add_subheading(slide, 7.85, 1.18, 4.93, "What the Benchmark Shows", 15.5)
    add_bullets(
        slide,
        7.85,
        1.52,
        4.93,
        2.40,
        [
            ("Much Faster:", "Exact optimization solves in seconds, while Deep RL needed over 10 hours to train on CapeTown1."),
            ("Shorter First-Access Roads:", "When every home is first connected, Deep RL builds 9%–31% longer roads than exact math."),
            ("Fewer Homes Hit:", "Smart detour routing cuts 4 m building hits by 24%–33% compared with shortest roads."),
            ("Why DRL Roads Are Long:", "Deep RL keeps adding extra loops afterward—tripling road length to shorten walking trips."),
        ],
        size_pt=12,
        space_after_pt=3,
    )

    add_rvce_table(
        slide,
        0.55,
        4.04,
        12.23,
        2.78,
        [
            ["Benchmark Map", "Method", "Final Road", "Road at 1st Access", "Avg Walk", "4 m Hits", "Runtime / Training"],
            ["Epworth (no bldgs)", "Shortest Exact / DRL", "136 m / 575 m", "136 m / 178 m", "169 m / 74 m", "—", "0.3 s / ~46 core-h"],
            ["CapeTown1 (34 bldgs)", "Shortest / Aware / DRL", "44 / 50 / 130 m", "44 / 50 / 48 m", "42 / 40 / 17 m", "17 / 13 / 28", "0.7 s / 83 s / 10.7 h"],
            ["CapeTown2 (59 bldgs)", "Shortest / Aware / DRL*", "104 / 116 / 255 m", "104 / 116 / 121 m", "62 / 53 / 28 m", "37 / 25 / 49*", "2.6 s / 6.8 m / Transfer"],
            ["Mumbai (88 bldgs)", "Shortest / Aware* / DRL*", "67 / 82 / 214 m", "67 / 82 / 76 m", "36 / 34 / 18 m", "52 / 35 / 70*", "42.6 s / 10 h / Transfer"],
        ],
        col_widths_frac=[1.85, 2.0, 1.55, 1.55, 1.35, 1.15, 2.0],
        font_pt=11,
        center_cols={2, 3, 4, 5, 6},
    )


def build_slide_15(prs: Presentation) -> None:
    """Results 5 (Quantitative Charts AFTER Road Plans): R2 Pareto & R3 Citywide."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 15, "Citywide Cost & Width Impact: Bengaluru & Freetown")

    add_picture_fit(
        slide,
        FIGS / "ppt_slide12_width_impact.png",
        left=0.55,
        top=1.16,
        max_width=6.60,
        max_height=2.62,
        center_x=True,
        center_y=True,
    )
    add_picture_fit(
        slide,
        FIGS / "ppt_slide12_pareto_performance.png",
        left=7.35,
        top=1.16,
        max_width=5.40,
        max_height=2.62,
        center_x=True,
        center_y=True,
    )

    add_subheading(slide, 0.55, 3.88, 4.95, "Main Lessons at City Scale", 15.5)
    add_bullets(
        slide,
        0.55,
        4.22,
        4.95,
        2.68,
        [
            ("Fast Solver Matches Exact Best:", "Across 160 Bengaluru blocks, the fast solver sits within 0.07% of the proven optimum."),
            ("Small Detours Save Many Homes:", "Adding 3.5% extra road length in Bengaluru spares ~1,700 buildings (and ~2,500 in Freetown)."),
            ("Width Drives Heavy Demolition:", "Widening roads from 4 m to 6 m multiplies severe demolitions 5–7× while emergency reach stays near 100%."),
        ],
        size_pt=12.5,
        space_after_pt=5,
    )

    add_rvce_table(
        slide,
        5.68,
        3.90,
        7.10,
        2.96,
        [
            ["City (Solved)", "Target & Width", "Strategy", "New Road", "Any Hits", "≥50% Hits"],
            ["Bengaluru (335 slums)", "Every home, 4 m", "Shortest road", "170 km", "28,644", "385"],
            ["Bengaluru (335 slums)", "Every home, 4 m", "Smart detour", "176 km", "26,949", "396"],
            ["Bengaluru (335 slums)", "Every home, 6 m", "Shortest road", "170 km", "29,773", "2,612"],
            ["Bengaluru (335 slums)", "1-plot back, 4 m", "Shortest road", "52 km (-70%)", "7,948", "140"],
            ["Freetown (1,200 blks)", "Every home, 4 m", "Shortest road", "654 km", "63,023", "1,181"],
            ["Freetown (1,200 blks)", "Every home, 6 m", "Shortest road", "654 km", "66,371", "6,363"],
            ["Freetown (1,200 blks)", "1-plot back, 4 m", "Shortest road", "332 km (-49%)", "29,928", "642"],
        ],
        col_widths_frac=[2.05, 1.48, 1.25, 1.42, 0.90, 0.90],
        font_pt=10.5,
        center_cols={3, 4, 5},
    )


def build_slide_16(prs: Presentation) -> None:
    """Results 6 (Quantitative Charts AFTER Road Plans): Two-Tier Streets & Civic Protection."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 16, "Why Two-Tier Streets (4 m Truck + 1.5 m Walk) Save Homes")

    add_picture_fit(
        slide,
        FIGS / "ppt_slide13_two_tier_dashboard.png",
        left=0.80,
        top=1.18,
        max_width=11.73,
        max_height=3.40,
        center_x=True,
        center_y=True,
    )

    add_rule(slide, 0.55, 4.66, 12.23)

    add_subheading(
        slide, 0.55, 4.76, 5.90, "Bengaluru (48 Slum Blocks: Two-Tier vs. Flat 4 m)", 15.5
    )
    add_bullets(
        slide,
        0.55,
        5.12,
        5.90,
        1.80,
        [
            ("37% Less Wide Paving:", "Needs ~18 km of 4 m truck road instead of ~28 km of wide roads everywhere."),
            ("30% Less Floor Space Lost:", "Total lost home space drops from ~15,700 m² down to ~10,900 m²."),
            ("Safer Across All Damage Tiers:", "Cuts severe demolitions and porch clips while still serving over 99% of homes."),
        ],
        size_pt=13,
        space_after_pt=4,
    )

    add_subheading(
        slide, 6.88, 4.76, 5.90, "Dar es Salaam, Tanzania (8 Blocks + Civic Protection)", 15.5
    )
    add_bullets(
        slide,
        6.88,
        5.12,
        5.90,
        1.80,
        [
            ("Strong Area Savings:", "Five medium blocks solve cleanly with 30%–52% less home area lost than flat 4 m roads."),
            ("Shows Real Bottlenecks Early:", "Protecting a church in Block 2 blocks 23 inner homes—alerting planners right away."),
            ("Large-Block Limit:", "Very dense blocks (440+ homes) still hit solver time limits and need splitting."),
        ],
        size_pt=13,
        space_after_pt=4,
    )


def build_slide_17(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rvce_chrome(slide, 17, "Simple, Honest, and Field-Ready Street Planning")

    slide.shapes.add_picture(
        str(SDG11_LOGO), Inches(12.22), Inches(0.12), Inches(0.88), Inches(0.88)
    )

    pillars = [
        (
            0.55,
            "1. Better Geometry + Fast Math",
            [
                ("Follows Open Gaps:", "Wall-based paths avoid slicing across roofs like older center-based methods."),
                ("Fast & Optimal:", "Exact math solves in seconds instead of hours of AI training."),
            ],
        ),
        (
            4.72,
            "2. Clearer Policy Choices",
            [
                ("Width Multiplies Loss:", "Widening roads from 4 m to 6 m causes 5–7× more severe demolitions."),
                ("Two-Tier Saves Homes:", "Pairing 4 m truck spines with 1.5 m walking lanes cuts paving 37% and floor loss 30%."),
            ],
        ),
        (
            8.89,
            "3. Built for Real Field Review",
            [
                ("Rejects Unsafe Roads:", "Checks real street entries and truck turns, falling back to walking paths when needed."),
                ("Ready for Co-Design:", "Exports clean QGIS maps and review points for on-site community checks."),
            ],
        ),
    ]
    for cx, hdr, bullets in pillars:
        add_subheading(slide, cx, 1.22, 3.90, hdr, 15.5)
        add_bullets(slide, cx, 1.58, 3.90, 2.00, bullets, size_pt=13, space_after_pt=5)

    add_rule(slide, 0.55, 3.74, 12.23)

    add_subheading(slide, 0.55, 3.88, 5.90, "What Still Needs Ground Verification", 15.5)
    add_bullets(
        slide,
        0.55,
        4.24,
        5.90,
        2.10,
        [
            ("Roofs vs. Real Doors:", "Satellite roofs can merge neighboring homes and do not show where front doors face."),
            ("On-Site Obstacles:", "Slopes, open drains, overhead wires, and community consent must be checked in person."),
            ("Very Large Blocks:", "Mega-blocks with 400+ homes still take too long without splitting into smaller zones."),
        ],
        size_pt=13,
        space_after_pt=5,
    )

    add_subheading(slide, 6.88, 3.88, 5.90, "Next Steps", 15.5)
    add_bullets(
        slide,
        6.88,
        4.24,
        5.90,
        2.10,
        [
            ("Field Survey Loop:", "Collect door locations, drain barriers, and road widths in QGIS, then re-run automatically."),
            ("Faster Mega-Block Solves:", "Split giant blocks into smaller zones and warm-start exact optimization."),
            ("Paper & Open Tools:", "Submit the journal paper and share the interactive Streamlit app and codebase."),
        ],
        size_pt=13,
        space_after_pt=5,
    )

    add_rule(slide, 2.60, 6.38, 8.13)
    add_paragraph_text(
        slide,
        0.55,
        6.46,
        12.23,
        0.44,
        "Thank You  —  Questions & Live QGIS / Streamlit Demo",
        "",
        size_pt=16,
        align=PP_ALIGN.CENTER,
        lead_color=RVCE_RED,
    )


def main() -> None:
    for required in (RVCE_LOGO, RVCE_GATE, SDG11_LOGO):
        if not required.exists():
            raise FileNotFoundError(f"Missing required presentation asset: {required}")

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    builders = [
        build_slide_01,
        build_slide_02,
        build_slide_03,
        build_slide_04,
        build_slide_05,
        build_slide_06,
        build_slide_07,
        build_slide_08,
        build_slide_09,
        build_slide_10,
        build_slide_11,
        build_slide_12,
        build_slide_13,
        build_slide_14,
        build_slide_15,
        build_slide_16,
        build_slide_17,
    ]
    for fn in builders:
        fn(prs)

    prs.save(str(OUT_PPT))
    print(f"Saved {OUT_PPT} ({len(prs.slides)} slides, {OUT_PPT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
