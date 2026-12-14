"""Build the project presentation (docs/AI602_Retail_BI_Copilot_Presentation.pptx).

Run from the project folder:
    python docs/build/diagrams.py      # figures first
    python docs/build/build_ppt.py

Every slide uses the same plain layout: white background, one accent colour,
Calibri text, title top-left, footer with the page number bottom-right.
Numbers on the slides come from facts.py, which reads data/sales.db.
"""
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from facts import get_facts

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "docs" / "build"
FIG = BUILD / "figures"
ASSETS = BUILD / "assets"
SHOTS = ROOT / "docs" / "screenshots"
OUT = ROOT / "docs" / "AI602_Retail_BI_Copilot_Presentation.pptx"

FONT = "Calibri"
NAVY = RGBColor(0x1B, 0x36, 0x5D)
ACCENT = RGBColor(0x1F, 0x5F, 0x8B)
GOLD = RGBColor(0xB7, 0x79, 0x1F)
INK = RGBColor(0x22, 0x2B, 0x36)
MUTED = RGBColor(0x5B, 0x67, 0x75)
LINE = RGBColor(0xD5, 0xDC, 0xE4)
CARD = RGBColor(0xF4, 0xF7, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

SW, SH = 13.333, 7.5          # 16:9 slide in inches
MX = 0.6                      # left / right margin
BODY_TOP = 1.45
BODY_BOTTOM = 6.75
FOOTER = "Retail Sales BI Copilot  ·  AI-602 Agentic AI-Driven BI  ·  SASCMA English Medium College, Surat"


# ---------------------------------------------------------------- helpers
def text(slide, x, y, w, h, paras, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, spacing=6, italic=False):
    """Add a text box. paras is a string or a list of strings / (runs) lists."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, Inches(0.02))
    if isinstance(paras, str):
        paras = [paras]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        runs = para if isinstance(para, list) else [(para, bold)]
        for t, b in runs:
            r = p.add_run()
            r.text = t
            f = r.font
            f.name, f.size, f.bold, f.italic = FONT, Pt(size), b, italic
            f.color.rgb = color
    return tb


def bullets(slide, x, y, w, h, items, size=20, gap=12):
    """Bullet list. Each item is plain text or (bold lead, rest)."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        p.line_spacing = 1.05
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(int(Inches(0.32))))
        pPr.set("indent", str(-int(Inches(0.32))))
        bu = pPr.makeelement(qn("a:buClr"), {})
        clr = bu.makeelement(qn("a:srgbClr"), {"val": "1F5F8B"})
        bu.append(clr)
        pPr.append(bu)
        bf = pPr.makeelement(qn("a:buFont"), {"typeface": "Arial"})
        pPr.append(bf)
        pPr.append(pPr.makeelement(qn("a:buChar"), {"char": "•"}))
        lead, rest = item if isinstance(item, tuple) else ("", item)
        for t, b in ((lead, True), (rest, False)):
            if not t:
                continue
            r = p.add_run()
            r.text = t
            r.font.name, r.font.size, r.font.bold = FONT, Pt(size), b
            r.font.color.rgb = NAVY if b else INK
    return tb


def plain(shape):
    """Drop the theme style, which adds a shadow in some viewers."""
    style = shape._element.find(qn("p:style"))
    if style is not None:
        shape._element.remove(style)
    return shape


def line(slide, x1, y1, x2, y2, color, width, arrow=False):
    ln = plain(slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)))
    ln.line.color.rgb = color
    ln.line.width = Pt(width)
    if arrow:
        el = ln.line._get_or_add_ln()
        el.append(el.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))
    return ln


def box(slide, x, y, w, h, fill=CARD, line=LINE, shape=MSO_SHAPE.RECTANGLE, lw=1.0):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.shadow.inherit = False
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.06
    s.text_frame.text = ""
    return plain(s)


def picture(slide, path, x, y, w, h, border=True, align="center"):
    """Fit an image inside (x, y, w, h) keeping its aspect ratio."""
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    px = x + (w - pw) / 2 if align == "center" else x
    py = y + (h - ph) / 2
    pic = slide.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(pw), Inches(ph))
    if border:
        pic.line.color.rgb = LINE
        pic.line.width = Pt(1)
    return px, py, pw, ph


def caption(slide, x, y, w, t):
    text(slide, x, y, w, 0.35, t, size=13, color=MUTED, align=PP_ALIGN.CENTER, italic=True)


class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(SW), Inches(SH)
        self.blank = self.prs.slide_layouts[6]
        self.n = 0
        self.titles = []

    def slide(self, title=None, numbered=True):
        s = self.prs.slides.add_slide(self.blank)
        self.n += 1
        if title:
            self.titles.append((self.n, title))
            text(s, MX, 0.42, SW - 2 * MX, 0.7, title, size=32, color=NAVY, bold=True, anchor=MSO_ANCHOR.MIDDLE)
            line(s, MX, 1.17, MX + 1.1, 1.17, GOLD, 3)
        if numbered:
            line(s, MX, 6.98, SW - MX, 6.98, LINE, 0.75)
            text(s, MX, 7.03, 9.5, 0.3, FOOTER, size=11, color=MUTED)
            text(s, SW - MX - 1.0, 7.03, 1.0, 0.3, str(self.n), size=11, color=MUTED, align=PP_ALIGN.RIGHT)
        return s

    def save(self):
        props = self.prs.core_properties
        props.author = "Namya Mehta, Fravash Gulestan"
        props.last_modified_by = "Namya Mehta"
        props.title = "Retail Sales BI Copilot"
        props.subject = "AI-602 Agentic AI-Driven BI, TYBCA (AI) Semester 6"
        props.comments = ""
        props.keywords = "Agentic AI, Business Intelligence, Power BI, LangGraph, RAG"
        props.revision = 1
        self.prs.save(OUT)


# ---------------------------------------------------------------- slides
def cover(d):
    s = d.slide(numbered=False)
    box(s, 0, 0, SW, 0.12, fill=NAVY, line=None)
    text(s, MX, 0.3, 6, 0.4, "TYBCA [AI] - SEM 6", size=14, color=MUTED, bold=True)
    picture(s, ASSETS / "college_banner.png", 3.4, 0.75, 6.5, 1.55, border=False)
    text(s, 0, 2.55, SW, 0.4, "A PROJECT ON", size=16, color=MUTED, bold=True, align=PP_ALIGN.CENTER)
    text(s, 0, 2.95, SW, 0.9, "Retail Sales BI Copilot", size=46, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
    text(s, 0, 3.85, SW, 0.45, "Agentic AI-Driven Business Intelligence System  ·  AI-602", size=20,
         color=ACCENT, align=PP_ALIGN.CENTER)
    picture(s, ASSETS / "college_seal.png", SW / 2 - 0.55, 4.45, 1.1, 1.1, border=False)
    text(s, 1.2, 5.75, 4.5, 0.9, [[("GUIDED BY", True)], [("Dr. Nitesh Patel", False)]], size=16, color=INK,
         spacing=2)
    text(s, SW - 5.7, 5.75, 4.5, 0.9,
         [[("SUBMITTED BY", True)], [("Namya Mehta - 3143", False)], [("Fravash Gulestan - 3120", False)]],
         size=16, color=INK, align=PP_ALIGN.RIGHT, spacing=2)
    text(s, 0, 6.05, SW, 0.4, "YEAR 2026-27", size=16, color=INK, bold=True, align=PP_ALIGN.CENTER)
    box(s, 0, SH - 0.5, SW, 0.5, fill=NAVY, line=None)
    text(s, 0, SH - 0.5, SW, 0.5, "SASCMA English Medium College, Surat", size=14, color=WHITE,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)




















def thanks(d):
    s = d.slide(numbered=False)
    box(s, 0, 0, SW, 0.12, fill=NAVY, line=None)
    text(s, 0, 2.2, SW, 1.0, "Thank you", size=54, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
    text(s, 0, 3.25, SW, 0.5, "Retail Sales BI Copilot: Agentic AI-Driven Business Intelligence System", size=20,
         color=ACCENT, align=PP_ALIGN.CENTER)
    text(s, 0, 4.2, SW, 0.4, "Namya Mehta - 3143        Fravash Gulestan - 3120", size=18, color=INK, bold=True,
         align=PP_ALIGN.CENTER)
    text(s, 0, 4.7, SW, 0.4, "Guided by Dr. Nitesh Patel", size=16, color=MUTED, align=PP_ALIGN.CENTER)
    text(s, 0, 5.3, SW, 0.4, "Questions are welcome.", size=16, color=MUTED, align=PP_ALIGN.CENTER, italic=True)
    box(s, 0, SH - 0.5, SW, 0.5, fill=NAVY, line=None)
    text(s, 0, SH - 0.5, SW, 0.5, "SASCMA English Medium College, Surat  ·  TYBCA [AI] - SEM 6  ·  2026-27",
         size=14, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def problem_goals(d, f):
    s = d.slide("Problem and objectives")
    w = (SW - 2 * MX - 0.5) / 2
    cols = (("The problem", [
                ("Fixed dashboards: ", "every new question waits for an analyst."),
                ("Late warnings: ", "sales drops and money-losing discounts are found after the damage."),
                ("Slow reports: ", "the monthly summary is written by hand."),
                ("Risky raw LLM: ", "it could change data, show customer names or invent numbers.")]),
            ("What we built", [
                ("Power BI dashboard ", f"on {f['lines']:,} Superstore order lines (2014 to 2017)."),
                ("Python middleware ", "for safe SQL, search and logging."),
                ("Multi-agent system ", "under a LangGraph Planner, with RAG for policy questions."),
                ("Streamlit app ", "with human approval, guardrails, privacy and an audit log.")]))
    for i, (head, items) in enumerate(cols):
        x = MX + i * (w + 0.5)
        box(s, x, BODY_TOP + 0.15, w, 5.0, fill=CARD, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x + 0.35, BODY_TOP + 0.35, w - 0.7, 0.5, head, size=24, color=NAVY, bold=True)
        bullets(s, x + 0.35, BODY_TOP + 1.05, w - 0.7, 4.0, items, size=19, gap=14)


def how_it_works(d):
    s = d.slide("How it works")
    labels = [("1", "Ask", "Request in plain English"), ("2", "Plan", "Planner picks agents"),
              ("3", "Approve", "A person checks the plan"), ("4", "Run", "Agents do the work"),
              ("5", "Answer", "Charts, sources, PDF")]
    n, gap = len(labels), 0.32
    w = (SW - 2 * MX - gap * (n - 1)) / n
    y, h = BODY_TOP + 0.1, 1.75
    for i, (num, head, body) in enumerate(labels):
        x = MX + i * (w + gap)
        fill = RGBColor(0xFF, 0xF6, 0xE5) if head == "Approve" else CARD
        edge = GOLD if head == "Approve" else ACCENT
        box(s, x, y, w, h, fill=fill, line=edge, shape=MSO_SHAPE.ROUNDED_RECTANGLE, lw=1.5)
        text(s, x, y + 0.15, w, 0.5, f"{num}  {head}", size=24, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        text(s, x + 0.15, y + 0.8, w - 0.3, 0.8, body, size=16, color=INK, align=PP_ALIGN.CENTER)
        if i < n - 1:
            line(s, x + w, y + h / 2, x + w + gap, y + h / 2, MUTED, 2, arrow=True)
    text(s, MX, y + h + 0.3, SW - 2 * MX, 0.45, "The six agents", size=22, color=NAVY, bold=True)
    agents = [("Planner", "JSON plan, waits for approval"), ("Analyst", "English to read-only SQL"),
              ("Forecast", "Holt-Winters with its own error"), ("Risk", "Drops, losses, bad discounts"),
              ("Knowledge", "RAG answers with the source"), ("Report", "Fact-checked summary and PDF")]
    n, gap = len(agents), 0.25
    w = (SW - 2 * MX - gap * (n - 1)) / n
    y2 = y + h + 0.9
    for i, (head, body) in enumerate(agents):
        x = MX + i * (w + gap)
        box(s, x, y2, w, 1.7, fill=CARD, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        box(s, x, y2, w, 0.07, fill=ACCENT, line=None)
        text(s, x + 0.15, y2 + 0.2, w - 0.3, 0.45, head, size=19, color=NAVY, bold=True)
        text(s, x + 0.15, y2 + 0.7, w - 0.3, 0.95, body, size=15, color=INK)
    text(s, MX, 6.45, SW - 2 * MX, 0.4, "The graph pauses after the plan, so nothing reads the data until a person "
         "approves. Every step is written to the audit log.", size=15, color=MUTED, align=PP_ALIGN.CENTER)


def shots(d, title, items, h=4.6):
    """Two or three screenshots side by side, each with a caption."""
    s = d.slide(title)
    n, gap = len(items), 0.35
    w = (SW - 2 * MX - gap * (n - 1)) / n
    for i, (img, cap) in enumerate(items):
        x = MX + i * (w + gap)
        px, py, pw, ph = picture(s, img, x, BODY_TOP + 0.2, w, h)
        caption(s, x, py + ph + 0.1, w, cap)
    return s


def safety_tests(d, f):
    s = d.slide("Safety and testing")
    tiles = [(f"{f['tests']} / {f['tests']}", "automated tests pass", "fake LLM, so no GPU is needed"),
             (f"{f['mape']:.1f}%", "forecast error (MAPE)", "on 6 months held back from the model"),
             ("Blocked", "write queries", "DELETE, DROP, UPDATE never reach the data"),
             ("Checked", "report numbers", "matched to the data within 0.3%")]
    n, gap = len(tiles), 0.35
    w = (SW - 2 * MX - gap * (n - 1)) / n
    y, h = BODY_TOP + 0.15, 2.3
    for i, (big, head, small) in enumerate(tiles):
        x = MX + i * (w + gap)
        box(s, x, y, w, h, fill=CARD, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x, y + 0.2, w, 0.8, big, size=36, color=ACCENT, bold=True, align=PP_ALIGN.CENTER)
        text(s, x, y + 1.05, w, 0.4, head, size=19, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        text(s, x + 0.2, y + 1.5, w - 0.4, 0.7, small, size=14, color=MUTED, align=PP_ALIGN.CENTER)
    bullets(s, MX + 0.1, y + h + 0.4, SW - 2 * MX - 0.2, 2.4, [
        ("Read-only and private: ", "only one SELECT query, database opened read-only, no customer names stored."),
        ("Human in the loop: ", "plans need approval; steps can be removed or the plan rejected."),
        ("Grounded: ", "RAG answers only from documents with the source; report numbers are fact-checked."),
        ("Audit log: ", "every plan, approval, agent run and error is saved with the time."),
    ], size=19, gap=10)


def findings_conclusion(d, f):
    s = d.slide("Findings and conclusion")
    w = (SW - 2 * MX - 0.5) / 2
    m = f["forecast"]
    cols = (("What the data showed", [
                ("Overall: ", f"${f['sales_m']:.2f}M sales, {f['margin']:.1f}% margin; 2017 sales "
                              f"+{f['sales_growth']:.1f}%, profit +{f['profit_growth']:.1f}%."),
                ("Discounts: ", f"30% or more lost ${-f['loss_30']:,.0f}; safe limit {f['safe_cap']}%."),
                ("Products: ", f"Tables lose ${-f['tables_profit']:,.0f} ({f['tables_margin']:.1f}% margin)."),
                ("Forecast 2018: ", ", ".join(f"${v:,.0f} {k}" for k, v in m) + ".")]),
            ("Conclusion and next steps", [
                "A working, safe multi-agent BI copilot next to a Power BI dashboard.",
                "Runs free on a student laptop with a local LLM.",
                ("Next: ", "live database with scheduled refresh, weekly risk email, what-if questions, "
                           "login with roles.")]))
    for i, (head, items) in enumerate(cols):
        x = MX + i * (w + 0.5)
        box(s, x, BODY_TOP + 0.15, w, 5.0, fill=CARD, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        text(s, x + 0.35, BODY_TOP + 0.35, w - 0.7, 0.5, head, size=24, color=NAVY, bold=True)
        bullets(s, x + 0.35, BODY_TOP + 1.05, w - 0.7, 4.0, items, size=21, gap=18)


def build():
    f = get_facts()
    d = Deck()
    cover(d)
    problem_goals(d, f)
    how_it_works(d)
    s = d.slide("System architecture")
    px, py, pw, ph = picture(s, FIG / "fig_architecture.png", MX - 0.2, 1.3, 7.6, 5.6, border=False,
                             align="left")
    bullets(s, px + pw + 0.3, BODY_TOP + 0.3, SW - MX - px - pw - 0.3, 5.0, [
        ("Presentation: ", "Streamlit app for the user, Power BI for the dashboard."),
        ("Orchestration: ", "the LangGraph Planner and the LLM switch."),
        ("Agents: ", "five specialists that do the work."),
        ("Tools: ", "the Python middleware: safe SQL, search, audit log."),
        ("Data: ", "SQLite database, policy documents and the log file."),
    ], size=19, gap=14)
    shots(d, "Power BI dashboard", [
        (ASSETS / "powerbi_overview.png", f"KPIs, sales vs last year, {f['lines']:,} order lines"),
        (ASSETS / "powerbi_products_risk.png", "Products, discount bands and the biggest losses")])
    shots(d, "Copilot in action", [
        (SHOTS / "copilot_plan.jpg", "The Planner shows its plan and waits for approval"),
        (SHOTS / "analyst.jpg", "A question answered with SQL, a table and a chart")])
    shots(d, "Forecast, risk and report", [
        (SHOTS / "forecast.jpg", "Forecast with an 80% range"),
        (SHOTS / "risk.jpg", "Risk alerts explained by the LLM"),
        (SHOTS / "report.jpg", "Fact-checked executive report")], h=4.3)
    safety_tests(d, f)
    findings_conclusion(d, f)
    thanks(d)
    d.save()
    print("Saved", OUT, f"({d.n} slides)")


if __name__ == "__main__":
    build()
