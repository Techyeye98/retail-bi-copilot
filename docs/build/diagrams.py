"""Draws the report and slide diagrams (architecture, DFD level 0 and 1, database design, planner flow).

Run from the project folder:  python docs/build/diagrams.py
Output: docs/build/figures/*.png

Every arrow is computed from the edges of the shapes it joins, so it starts and ends exactly on a box.
All drawing units are inches, so font sizes and line widths look the same on every figure.
"""
from math import sqrt
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch, Rectangle

OUT = Path(__file__).resolve().parent / "figures"

FONT = "DejaVu Sans"
INK = "#1F2933"
MUTED = "#52606D"
LINE = "#3E4C59"
STYLE = {   # kind: (fill, edge)
    "process": ("#E8F1F8", "#1F5F8B"),
    "external": ("#FFF6E5", "#B7791F"),
    "store": ("#F2F4F6", "#52606D"),
    "human": ("#FFF6E5", "#B7791F"),
    "stop": ("#FDECEC", "#B42318"),
    "group": ("#FAFBFC", "#9AA5B1"),
    "header": ("#1F5F8B", "#1F5F8B"),
}
TITLE_PT, SUB_PT, LABEL_PT = 12.5, 10, 9.5
LW = 1.4


class Shape:
    """A box (rect / store / group) or an ellipse. x, y is the centre; w, h the full size (inches)."""

    def __init__(self, ax, x, y, w, h, title="", sub="", kind="process", ellipse=False, sid=None):
        self.ax, self.x, self.y, self.w, self.h = ax, x, y, w, h
        self.ellipse = ellipse
        fill, edge = STYLE[kind]
        if ellipse:
            ax.add_patch(Ellipse((x, y), w, h, facecolor=fill, edgecolor=edge, lw=LW, zorder=2))
        elif kind == "group":
            ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.08",
                                        facecolor=fill, edgecolor=edge, lw=1.1, ls=(0, (4, 3)), zorder=1))
        elif kind == "store":   # Gane-Sarson data store: closed box with an ID strip on the left
            ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, facecolor=fill, edgecolor=edge, lw=LW, zorder=2))
            if sid:
                ax.plot([x - w / 2 + 0.42] * 2, [y - h / 2, y + h / 2], color=edge, lw=LW, zorder=3)
                ax.text(x - w / 2 + 0.21, y, sid, ha="center", va="center", fontsize=SUB_PT, color=INK,
                        fontweight="bold", family=FONT, zorder=4)
                x = x + 0.21   # centre the text in the part right of the strip
        elif kind == "external":
            ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, facecolor=fill, edgecolor=edge, lw=LW, zorder=2))
        else:
            ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.09",
                                        facecolor=fill, edgecolor=edge, lw=LW, zorder=2))
        if title and kind != "group":
            n = sub.count("\n") + 1 if sub else 0
            ty = y + (0.12 + 0.1 * (n - 1) if sub else 0)
            ax.text(x, ty, title, ha="center", va="center", fontsize=TITLE_PT, fontweight="bold", color=INK,
                    family=FONT, zorder=4)
            if sub:
                ax.text(x, y - 0.17 + 0.05 * (n - 1), sub, ha="center", va="center", fontsize=SUB_PT, color=MUTED, family=FONT,
                        zorder=4, linespacing=1.25)
        elif title:   # group: caption in the top-left corner
            ax.text(self.x - w / 2 + 0.12, y + h / 2 - 0.08, title, ha="left", va="top", fontsize=SUB_PT,
                    color=MUTED, fontweight="bold", family=FONT, zorder=4)

    # --- points exactly on the outline ---
    def at(self, side, offset=0.0):
        """Point on the outline. side: left/right/top/bottom. offset moves along that side
        (up for left/right, right for top/bottom). For an ellipse the point is solved on the curve."""
        x, y, a, b = self.x, self.y, self.w / 2, self.h / 2
        if self.ellipse:
            if side in ("left", "right"):
                dx = a * sqrt(max(0.0, 1 - (offset / b) ** 2))
                return (x - dx if side == "left" else x + dx, y + offset)
            dy = b * sqrt(max(0.0, 1 - (offset / a) ** 2))
            return (x + offset, y + dy if side == "top" else y - dy)
        return {"left": (x - a, y + offset), "right": (x + a, y + offset),
                "top": (x + offset, y + b), "bottom": (x + offset, y - b)}[side]


def arrow(ax, pts, label=None, seg=None, where="above", both=False, t=0.5):
    """Poly-line through pts with an arrow head at the end (and the start if both).
    label is written beside segment seg (default: the longest one)."""
    for p, q in zip(pts[:-2], pts[1:-1]):
        ax.plot([p[0], q[0]], [p[1], q[1]], color=LINE, lw=1.3, zorder=1.5, solid_capstyle="butt")
    ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="<|-|>" if both and len(pts) == 2 else "-|>",
                                 mutation_scale=13, color=LINE, lw=1.3, shrinkA=0, shrinkB=0, zorder=1.6))
    if both and len(pts) > 2:
        ax.add_patch(FancyArrowPatch(pts[1], pts[0], arrowstyle="-|>", mutation_scale=13, color=LINE, lw=1.3,
                                     shrinkA=0, shrinkB=0, zorder=1.6))
    if label:
        if seg is None:
            seg = max(range(len(pts) - 1), key=lambda i: abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1]))
        (x1, y1), (x2, y2) = pts[seg], pts[seg + 1]
        mx, my = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        kw = dict(fontsize=LABEL_PT, color=MUTED, family=FONT, zorder=5)
        if where == "above":
            ax.text(mx, my + 0.07, label, ha="center", va="bottom", **kw)
        elif where == "below":
            ax.text(mx, my - 0.07, label, ha="center", va="top", **kw)
        elif where == "right":
            ax.text(mx + 0.08, my, label, ha="left", va="center", **kw)
        elif where == "left":
            ax.text(mx - 0.08, my, label, ha="right", va="center", **kw)


def canvas(w, h, title):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.set_aspect("equal")
    ax.axis("off")
    if title:
        ax.text(w / 2, h - 0.3, title, ha="center", va="center", fontsize=14, fontweight="bold", color=INK,
                family=FONT)
    return fig, ax


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=220, facecolor="white")
    plt.close(fig)


# ------------------------------------------------------------------ figures
def architecture():
    W, H = 10.0, 8.3
    fig, ax = canvas(W, H, "System architecture")
    bands = [("Presentation", 6.65, 7.75), ("Orchestration", 5.35, 6.35), ("Agents", 3.85, 5.05),
             ("Tools", 2.35, 3.55), ("Data", 0.15, 2.05)]
    for name, y0, y1 in bands:
        ax.add_patch(Rectangle((0.15, y0), W - 0.3, y1 - y0, facecolor="#F7F9FB", edgecolor="#E4E7EB", lw=0.8,
                               zorder=0))
        ax.text(0.36, (y0 + y1) / 2, name, ha="center", va="center", fontsize=SUB_PT, fontweight="bold",
                color=MUTED, family=FONT, rotation=90)
    cw, gap, x0 = 1.6, 0.2, 0.85
    cols = [x0 + cw / 2 + i * (cw + gap) for i in range(5)]       # 5 equal columns
    span = lambda i, j: ((cols[i] + cols[j]) / 2, cols[j] - cols[i] + cw)

    pbi = Shape(ax, cols[0], 7.2, cw, 0.76, "Power BI", "dashboard.pbix", "external")
    x, w = span(1, 3)
    app = Shape(ax, x, 7.2, w, 0.76, "Streamlit web app", "Overview, Copilot, Analyst, Forecast, Risk, Report, Audit")
    user = Shape(ax, cols[4], 7.2, cw, 0.76, "User", "manager", "external")
    arrow(ax, [user.at("left"), app.at("right")])

    x, w = span(0, 3)
    plan = Shape(ax, x, 5.85, w, 0.76, "Planner agent (LangGraph)",
                 "plan  ->  human approval  ->  execute  ->  synthesize")
    llm = Shape(ax, cols[4], 5.85, cw, 0.76, "LLM switch", "Ollama, Groq\nor Gemini")
    arrow(ax, [app.at("bottom"), plan.at("top", app.x - plan.x)], "request, approval", where="right")
    arrow(ax, [plan.at("right"), llm.at("left")])

    x, w = span(0, 4)
    grp = Shape(ax, x, 4.45, w + 0.2, 1.08, "", kind="group")
    names = [("Analyst", "text to SQL"), ("Forecast", "Holt-Winters"), ("Risk", "early warning"),
             ("Knowledge", "RAG"), ("Report", "fact-checked")]
    for i, (n, sub) in enumerate(names):
        Shape(ax, cols[i], 4.45, cw, 0.76, n, sub)
    arrow(ax, [plan.at("bottom"), grp.at("top", plan.x - grp.x)], "approved steps", where="right")

    x, w = span(0, 2)
    sql = Shape(ax, x, 2.95, w, 0.76, "SQL tool + guardrails", "SELECT only, one statement, read-only database")
    rag = Shape(ax, cols[3], 2.95, cw, 0.76, "RAG tool", "TF-IDF or Chroma")
    aud = Shape(ax, cols[4], 2.95, cw, 0.76, "Audit logger", "core/audit.py")
    gb = grp.y - grp.h / 2
    arrow(ax, [(sql.x, gb), sql.at("top")], "queries", where="right")
    arrow(ax, [(rag.x, gb), rag.at("top")], "search", where="right")
    arrow(ax, [(aud.x, gb), aud.at("top")], "events", where="right")

    db = Shape(ax, sql.x, 1.55, sql.w, 0.62, "sales.db", "SQLite, table orders, 9,994 rows", "store", sid="D1")
    kn = Shape(ax, cols[3], 1.55, cw, 0.62, "knowledge/", "", "store", sid="D2")
    lg = Shape(ax, cols[4], 1.55, cw, 0.62, "audit.jsonl", "", "store", sid="D3")
    arrow(ax, [sql.at("bottom"), db.at("top")], "read-only", where="right")
    arrow(ax, [rag.at("bottom"), kn.at("top")])
    arrow(ax, [aud.at("bottom"), lg.at("top")])

    pcsv = Shape(ax, cols[0], 0.6, cw, 0.62, "Power BI CSV", "no customer names", "store")
    x, w = span(1, 2)
    load = Shape(ax, x, 0.6, w, 0.62, "data/load_data.py", "reads the Kaggle CSV", "external")
    arrow(ax, [load.at("top"), db.at("bottom", load.x - db.x)], "builds", where="right")
    arrow(ax, [load.at("left"), pcsv.at("right")])
    gx = x0 - 0.12          # gutter left of the first column
    arrow(ax, [pcsv.at("left"), (gx, pcsv.y), (gx, pbi.y - 0.2), pbi.at("left", -0.2)])
    save(fig, "fig_architecture")


def dfd0():
    W, H = 10.0, 5.6
    fig, ax = canvas(W, H, "Data flow diagram, level 0 (context)")
    p = Shape(ax, 5.0, 2.75, 3.0, 1.7, "0.0", "Retail Sales BI Copilot", ellipse=True)
    user = Shape(ax, 1.05, 2.75, 1.6, 0.9, "User", "manager", "external")
    llm = Shape(ax, 8.95, 2.75, 1.6, 0.9, "LLM", "Ollama / cloud", "external")
    d1 = Shape(ax, 3.55, 4.65, 2.3, 0.6, "sales.db", "", "store", sid="D1")
    d2 = Shape(ax, 6.45, 4.65, 2.3, 0.6, "knowledge/", "", "store", sid="D2")
    d3 = Shape(ax, 5.0, 0.6, 2.3, 0.6, "audit log", "", "store", sid="D3")
    arrow(ax, [user.at("right", 0.2), p.at("left", 0.2)], "question, approval", where="above")
    arrow(ax, [p.at("left", -0.2), user.at("right", -0.2)],
          "answer, charts, PDF", where="below")
    arrow(ax, [p.at("right", 0.2), llm.at("left", 0.2)], "prompt", where="above")
    arrow(ax, [llm.at("left", -0.2), p.at("right", -0.2)], "text", where="below")
    for d, a, b, up, down in ((d1, -1.25, -0.85, "rows", "SELECT query"), (d2, 0.85, 1.25, "chunks", "search")):
        arrow(ax, [p.at("top", a), d.at("bottom", a - (d.x - p.x))], down, where="left")
        arrow(ax, [d.at("bottom", b - (d.x - p.x)), p.at("top", b)], up, where="right")
    arrow(ax, [p.at("bottom"), d3.at("top")], "plans, approvals, agent runs", where="right")
    save(fig, "fig_dfd0")


def dfd1():
    W, H = 10.0, 7.6
    fig, ax = canvas(W, H, "Data flow diagram, level 1")
    ew, eh = 2.1, 1.1
    yt, ym = 5.55, 3.3
    user = Shape(ax, 1.15, yt, 1.7, 0.85, "User", "manager", "external")
    p1 = Shape(ax, 4.0, yt, ew, eh, "1.0 Make plan", "Planner + LLM", ellipse=True)
    p2 = Shape(ax, 7.5, yt, ew + 0.2, eh, "2.0 Approve plan", "human in the loop", ellipse=True)
    p3 = Shape(ax, 7.5, ym, 2.5, eh + 0.1, "3.0 Run agents", "Analyst, Forecast, Risk,\nKnowledge, Report",
               ellipse=True)
    p4 = Shape(ax, 4.0, ym, ew, eh, "4.0 Combine", "synthesize answer", ellipse=True)
    p5 = Shape(ax, 1.15, ym, 1.8, eh, "5.0 Show", "Streamlit pages", ellipse=True)
    d1 = Shape(ax, 6.35, 0.95, 1.9, 0.6, "sales.db", "", "store", sid="D1")
    d2 = Shape(ax, 8.55, 0.95, 2.2, 0.6, "knowledge/", "", "store", sid="D2")
    d3 = Shape(ax, 3.0, 0.95, 2.3, 0.6, "audit log", "", "store", sid="D3")

    arrow(ax, [user.at("right"), p1.at("left")], "request", where="above")
    arrow(ax, [p1.at("right"), p2.at("left")], "proposed plan", where="above")
    top = 6.75
    arrow(ax, [user.at("top"), (user.x, top), (p2.x, top), p2.at("top")], "approve / edit / reject", seg=1,
          where="above")
    arrow(ax, [p2.at("bottom"), p3.at("top")], "approved steps", where="right")
    arrow(ax, [p3.at("left"), p4.at("right")], "agent results", where="above")
    arrow(ax, [p4.at("left"), p5.at("right")], "answer", where="above")
    arrow(ax, [p5.at("top"), user.at("bottom")], "answer, charts, PDF", where="right")
    arrow(ax, [p3.at("bottom", -0.8), d1.at("top", p3.x - 0.8 - d1.x)], "SQL", where="left")
    arrow(ax, [d1.at("top", p3.x - 0.4 - d1.x), p3.at("bottom", -0.4)], "rows", where="right", t=0.3)
    arrow(ax, [p3.at("bottom", 0.6), d2.at("top", p3.x + 0.6 - d2.x)], "query", where="left", t=0.3)
    arrow(ax, [d2.at("top", p3.x + 0.95 - d2.x), p3.at("bottom", 0.95)], "chunks", where="right")
    arrow(ax, [p4.at("bottom", -0.6), d3.at("top", p4.x - 0.6 - d3.x)], "every step logged", where="left")
    ax.text(W - 0.15, 0.22, "LLM calls happen inside 1.0, 3.0 and 4.0 (see level 0).", ha="right", va="center",
            fontsize=LABEL_PT, color=MUTED, family=FONT, style="italic")
    save(fig, "fig_dfd1")


def database():
    W, H = 10.0, 7.0
    fig, ax = canvas(W, H, "Database design")
    cols = [("row_id", "INTEGER", "PK"), ("order_id", "TEXT", ""), ("order_date", "TEXT  YYYY-MM-DD", "FK"),
            ("ship_date", "TEXT", ""), ("ship_mode", "TEXT", ""), ("customer_id", "TEXT", ""),
            ("segment", "TEXT", ""), ("country, city, state", "TEXT", ""), ("postal_code", "INTEGER", ""),
            ("region", "TEXT", ""), ("product_id", "TEXT", ""), ("category", "TEXT", ""),
            ("sub_category", "TEXT", ""), ("product_name", "TEXT", ""), ("sales", "REAL", ""),
            ("quantity", "INTEGER", ""), ("discount", "REAL", ""), ("profit", "REAL", "")]

    def entity(x, top, w, name, note, rows, row_h=0.29):
        hh = 0.46
        h = hh + row_h * len(rows) + 0.12
        ax.add_patch(Rectangle((x, top - h), w, h, facecolor="white", edgecolor=STYLE["header"][1], lw=LW, zorder=2))
        ax.add_patch(Rectangle((x, top - hh), w, hh, facecolor=STYLE["header"][0], edgecolor=STYLE["header"][1],
                               lw=LW, zorder=2))
        ax.text(x + 0.14, top - hh / 2, name, ha="left", va="center", fontsize=TITLE_PT, fontweight="bold",
                color="white", family=FONT, zorder=3)
        ax.text(x + w - 0.14, top - hh / 2, note, ha="right", va="center", fontsize=SUB_PT, color="#DCEBF6",
                family=FONT, zorder=3)
        ys = {}
        for i, (c, t, k) in enumerate(rows):
            yy = top - hh - 0.06 - row_h * (i + 0.5)
            ys[c] = yy
            ax.text(x + 0.14, yy, k, ha="left", va="center", fontsize=SUB_PT - 1, fontweight="bold",
                    color="#B7791F", family=FONT, zorder=3)
            ax.text(x + 0.55, yy, c, ha="left", va="center", fontsize=SUB_PT, color=INK, family=FONT, zorder=3,
                    fontweight="bold" if k == "PK" else "normal")
            ax.text(x + w - 0.14, yy, t, ha="right", va="center", fontsize=SUB_PT - 0.5, color=MUTED, family=FONT,
                    zorder=3)
        return ys, h

    ox, ow = 0.35, 4.3
    ys, _ = entity(ox, 6.45, ow, "orders", "data/sales.db", cols)
    dx, dw = 6.0, 3.6
    dys, _ = entity(dx, 6.45, dw, "Date", "Power BI table",
                    [("Date", "DATE", "PK"), ("Year", "INTEGER", ""), ("Month No", "INTEGER", ""),
                     ("Month", "TEXT", ""), ("Year-Month", "TEXT", ""), ("Quarter", "TEXT", "")])
    # relationship: many orders rows to one Date row, drawn row to row
    y1, y2 = ys["order_date"], dys["Date"]
    xm = (ox + ow + dx) / 2
    pts = [(ox + ow, y1), (xm, y1), (xm, y2), (dx, y2)]
    for p, q in zip(pts[:-1], pts[1:]):
        ax.plot([p[0], q[0]], [p[1], q[1]], color=LINE, lw=1.3, zorder=1.5)
    # crow's foot (many) at orders, bar (one) at Date
    fx = ox + ow
    for dy in (-0.11, 0, 0.11):
        ax.plot([fx, fx + 0.22], [y1 + dy, y1], color=LINE, lw=1.3, zorder=1.6)
    ax.plot([dx - 0.16] * 2, [y2 - 0.11, y2 + 0.11], color=LINE, lw=1.3, zorder=1.6)
    ax.text(fx + 0.3, y1 - 0.1, "many", ha="left", va="top", fontsize=LABEL_PT, color=MUTED, family=FONT)
    ax.text(dx - 0.26, y2 + 0.1, "one", ha="right", va="bottom", fontsize=LABEL_PT, color=MUTED, family=FONT)
    # files used next to the database
    kn, _ = entity(dx, 3.85, dw, "knowledge chunk", "RAG, in memory",
                   [("source", "file name", ""), ("title", "TEXT", ""), ("text", "TEXT", ""), ("score", "REAL", "")])
    au, _ = entity(dx, 1.8, dw, "audit event", "logs/audit.jsonl",
                   [("time", "ISO text", ""), ("event", "TEXT", ""), ("question, agent, sql", "TEXT", "")])
    save(fig, "fig_database")


def planner():
    W, H = 11.0, 4.45
    fig, ax = canvas(W, H, "Planner workflow (LangGraph) with human in the loop")
    y, bh = 2.3, 0.8
    req = Shape(ax, 0.8, y, 1.2, bh, "Request", "in English", "external")
    plan = Shape(ax, 2.75, y, 1.6, bh, "plan", "LLM -> JSON steps")
    hum = Shape(ax, 5.05, y, 1.65, bh, "Approval", "approve, edit, reject", "human")
    exe = Shape(ax, 7.4, y, 1.5, bh, "execute", "run each agent")
    syn = Shape(ax, 9.85, y, 1.6, bh, "synthesize", "one final answer")
    rule = Shape(ax, plan.x, 3.55, 1.6, 0.7, "Rule planner", "fallback")
    stop = Shape(ax, hum.x, 0.75, 1.6, 0.7, "Stop", "nothing runs", "stop")
    log = Shape(ax, syn.x, 0.75, 1.7, 0.62, "audit log", "", "store", sid="D3")
    arrow(ax, [req.at("right"), plan.at("left")])
    arrow(ax, [plan.at("right"), hum.at("left")], "pause", where="above")
    arrow(ax, [hum.at("right"), exe.at("left")], "approved", where="above")
    arrow(ax, [exe.at("right"), syn.at("left")])
    arrow(ax, [plan.at("top"), rule.at("bottom")], "invalid JSON", where="right")
    arrow(ax, [hum.at("bottom"), stop.at("top")], "rejected", where="right")
    arrow(ax, [syn.at("bottom"), log.at("top")], "logged", where="right")
    ax.text(exe.x, y - 0.55, "Analyst, Forecast, Risk,\nKnowledge, Report", ha="center", va="top",
            fontsize=LABEL_PT, color=MUTED, family=FONT, linespacing=1.3)
    ax.text(hum.x, y + 0.55, "interrupt_before = execute", ha="center", va="bottom", fontsize=LABEL_PT,
            color=MUTED, family=FONT, style="italic")
    save(fig, "fig_planner")


def main():
    architecture()
    dfd0()
    dfd1()
    database()
    planner()
    print("Diagrams saved in", OUT)


if __name__ == "__main__":
    main()
