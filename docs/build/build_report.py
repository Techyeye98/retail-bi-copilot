"""Builds the project report: docs/AI602_Retail_BI_Copilot_Report.docx and .pdf.

Run from the project folder (diagrams.py first, so the figures exist):
    python docs/build/diagrams.py
    python docs/build/build_report.py

Numbers come from facts.py, the test table from a real pytest run, and the
page numbers in the index from the PDF itself (LibreOffice turns the .docx
into a PDF, the pages are read back, and the index is rebuilt until the page
numbers stop changing). Without LibreOffice only the .docx is written.
"""
import calendar
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facts import ROOT, get_facts, test_list  # noqa: E402
from agents.forecast import forecast  # noqa: E402

BUILD = Path(__file__).resolve().parent
FIG = BUILD / "figures"
ASSETS = BUILD / "assets"
SHOTS = ROOT / "docs" / "screenshots"
OUT_DOCX = ROOT / "docs" / "AI602_Retail_BI_Copilot_Report.docx"
OUT_PDF = ROOT / "docs" / "AI602_Retail_BI_Copilot_Report.pdf"

FONT = "Times New Roman"
AUTHORS = "Namya Mehta, Fravash Gulestan"
TEXT_W = 6.0   # inches between the margins

# Figures and tables in the order they appear. The number of each comes from this list,
# so the text can refer to a figure before or after it is placed.
FIGURES = OrderedDict([
    ("arch", (FIG / "fig_architecture.png", "System architecture of Retail Sales BI Copilot.")),
    ("dfd0", (FIG / "fig_dfd0.png", "Data flow diagram, Level 0 (context diagram).")),
    ("dfd1", (FIG / "fig_dfd1.png", "Data flow diagram, Level 1.")),
    ("db", (FIG / "fig_database.png", "Database design.")),
    ("planner", (FIG / "fig_planner.png", "Planner workflow with human-in-the-loop approval.")),
    ("overview", (SHOTS / "overview.jpg", "Overview page with KPIs and charts.")),
    ("plan", (SHOTS / "copilot_plan.jpg", "The planner's plan waiting for human approval.")),
    ("answer", (SHOTS / "copilot_answer.jpg", "Combined answer from the Forecast and Risk agents.")),
    ("analyst", (SHOTS / "analyst.jpg", "Analyst agent answering a question with SQL and a chart.")),
    ("blocked", (SHOTS / "blocked.jpg", "A request to delete data is blocked by the guardrail.")),
    ("forecast", (SHOTS / "forecast.jpg", "Forecast page.")),
    ("risk", (SHOTS / "risk.jpg", "Risk alerts page: summary and alerts.")),
    ("risk_charts", (SHOTS / "risk_charts.jpg", "Risk alerts page: discount chart, loss-making sub-categories "
                                                 "and year-over-year drops.")),
    ("knowledge", (SHOTS / "knowledge.jpg", "Policy question answered from company documents with sources.")),
    ("report", (SHOTS / "report.jpg", "Executive report page with the fact-check result.")),
    ("exec_pdf", (ASSETS / "executive_pdf.png", "The two pages of the generated executive PDF.")),
    ("audit", (SHOTS / "audit.jpg", "Safety rules and the audit log of agent actions.")),
    ("pbi1", (ASSETS / "powerbi_overview.png", "Power BI dashboard, Overview page.")),
    ("pbi2", (ASSETS / "powerbi_products_risk.png", "Power BI dashboard, Products and Risk page.")),
])
TABLES = OrderedDict([
    ("musts", "Course requirements and where they are met."),
    ("hw", "Hardware and software requirements."),
    ("stack", "Technology stack."),
    ("schema", "Columns of the orders table."),
    ("auto", "Automated test cases."),
    ("manual", "Manual system tests with the real LLM."),
    ("findings", "Sales and profit by region."),
    ("ethics", "Risks and the controls used in this project."),
    ("files", "Project files."),
])
F = {k: i + 1 for i, k in enumerate(FIGURES)}
T = {k: i + 1 for i, k in enumerate(TABLES)}


def money(v, dec=0):
    s = f"{abs(v):,.{dec}f}"
    return f"-${s}" if v < 0 else f"${s}"


def pct(v, dec=1):
    return f"{v:.{dec}f}%"


# ---------------------------------------------------------------- docx helpers
def _set_cell_shading(cell, hex_fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def _font(run, size=None, bold=None, italic=None, color=None, name=FONT):
    run.font.name = name
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), name)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def _field(paragraph, code):
    """Insert a Word field such as PAGE into a paragraph."""
    run = paragraph.add_run()
    for tag, text in (("begin", None), ("instr", code), ("separate", None), ("text", "1"), ("end", None)):
        if tag == "instr":
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = f" {text} "
        elif tag == "text":
            el = OxmlElement("w:t")
            el.text = text
        else:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        run._r.append(el)
    _font(run, size=10)
    return run


def _fix_widths(t, widths):
    """Write the column widths into the table grid too; LibreOffice and Word read them from there."""
    tbl = t._tbl
    tbl_pr = tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout"):
        old = tbl_pr.find(qn(tag))
        if old is not None:
            tbl_pr.remove(old)
    tw = OxmlElement("w:tblW")
    tw.set(qn("w:w"), str(int(sum(widths) * 1440)))
    tw.set(qn("w:type"), "dxa")
    tbl_pr.append(tw)
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tbl_pr.append(lay)
    for col, w in zip(tbl.tblGrid.findall(qn("w:gridCol")), widths):
        col.set(qn("w:w"), str(int(w * 1440)))


class Report:
    def __init__(self, pages: dict):
        self.pages = pages            # filled from the previous build: key -> page number
        self.doc = Document()
        self.toc = []                 # (kind, key, number, title) in document order
        self.placed_figs = []
        self.placed_tables = []
        self._styles()
        self._page_setup()

    # styles and page
    def _styles(self):
        st = self.doc.styles
        normal = st["Normal"]
        normal.font.name = FONT
        normal.font.size = Pt(12)
        normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), FONT)
        pf = normal.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.line_spacing = 1.5
        pf.space_after = Pt(6)
        pf.space_before = Pt(0)
        for name, size, before, after, page_break in (("Heading 1", 16, 0, 12, True),
                                                      ("Heading 2", 14, 12, 6, False)):
            h = st[name]
            h.font.name = FONT
            h.font.size = Pt(size)
            h.font.bold = True
            h.font.italic = False
            h.font.color.rgb = RGBColor(0, 0, 0)
            rpr = h.element.get_or_add_rPr()
            fonts = rpr.get_or_add_rFonts()
            for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
                fonts.set(qn(attr), FONT)
            for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                if fonts.get(qn(attr)) is not None:
                    del fonts.attrib[qn(attr)]
            hp = h.paragraph_format
            hp.space_before = Pt(before)
            hp.space_after = Pt(after)
            hp.keep_with_next = True
            hp.page_break_before = page_break
            hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
            hp.line_spacing = 1.15
        lb = st["List Bullet"]
        lb.font.name = FONT
        lb.font.size = Pt(12)
        lb.paragraph_format.space_after = Pt(3)
        lb.paragraph_format.line_spacing = 1.5
        lb.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    def _page_setup(self):
        s = self.doc.sections[0]
        s.page_width, s.page_height = Cm(21.0), Cm(29.7)
        s.top_margin = s.bottom_margin = s.right_margin = Inches(1)
        s.left_margin = Inches(1.25)
        s.header_distance = s.footer_distance = Inches(0.5)
        s.different_first_page_header_footer = True
        hp = s.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _font(hp.add_run("Retail Sales BI Copilot"), size=10, italic=True, color="555555")
        self._rule(hp, "bottom")
        fp = s.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        footer_style = self.doc.styles["Footer"]
        footer_style.font.size = Pt(10)
        footer_style.font.name = FONT
        for pos in (3.25, 6.5):   # the template's own centre and right tabs
            fp.paragraph_format.tab_stops.add_tab_stop(Inches(pos), WD_TAB_ALIGNMENT.CLEAR)
        fp.paragraph_format.tab_stops.add_tab_stop(Inches(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
        self._rule(fp, "top")
        _font(fp.add_run("SASCMA English Medium College, Surat\tPage "), size=10, color="555555")
        _field(fp, "PAGE")

    @staticmethod
    def _rule(paragraph, side):
        ppr = paragraph._p.get_or_add_pPr()
        bdr = OxmlElement("w:pBdr")
        el = OxmlElement(f"w:{side}")
        for k, v in (("val", "single"), ("sz", "4"), ("space", "4"), ("color", "999999")):
            el.set(qn(f"w:{k}"), v)
        bdr.append(el)
        ppr.append(bdr)

    # text blocks
    def p(self, text="", bold=False, italic=False, size=None, align=None, after=None, before=None, keep=False,
          spacing=None):
        para = self.doc.add_paragraph()
        if text:
            self._runs(para, text, bold=bold, italic=italic, size=size)
        pf = para.paragraph_format
        if align is not None:
            pf.alignment = align
        if after is not None:
            pf.space_after = Pt(after)
        if before is not None:
            pf.space_before = Pt(before)
        if spacing is not None:
            pf.line_spacing = spacing
        pf.keep_with_next = keep
        return para

    @staticmethod
    def _runs(para, text, **kw):
        """**bold** inside a string becomes a bold run."""
        for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
            if part:
                r = para.add_run(part)
                _font(r, size=kw.get("size"), bold=True if i % 2 else kw.get("bold"), italic=kw.get("italic"))

    def bullets(self, items):
        for it in items:
            para = self.doc.add_paragraph(style="List Bullet")
            self._runs(para, it)

    def h1(self, number, title, key):
        text = f"{number}. {title}" if number else title
        self.doc.add_heading(text, level=1)
        self.toc.append(("h1", key, number, title, text))

    def h2(self, number, title, key):
        text = f"{number} {title}"
        self.doc.add_heading(text, level=2)
        self.toc.append(("h2", key, number, title, text))

    def front_title(self, text):
        para = self.p(text, bold=True, size=16, align=WD_ALIGN_PARAGRAPH.CENTER, after=12, keep=True)
        para.paragraph_format.page_break_before = True
        return para

    def figure(self, key, width=TEXT_W):
        path, caption = FIGURES[key]
        assert len(self.placed_figs) + 1 == F[key], f"figure {key} placed out of order"
        self.placed_figs.append(key)
        para = self.doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.keep_with_next = True
        para.paragraph_format.space_before = Pt(6)
        para.paragraph_format.space_after = Pt(2)
        para.paragraph_format.line_spacing = 1.0
        para.add_run().add_picture(str(path), width=Inches(width))
        cap = self.p(f"Figure {F[key]}: {caption}", italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER,
                     after=12, spacing=1.15)
        cap.runs[0].font.italic = True
        self.toc.append(("fig", key, F[key], caption, f"Figure {F[key]}:"))

    def table(self, key, headers, rows, widths, size=10.5, bold_first_col=False):
        assert len(self.placed_tables) + 1 == T[key], f"table {key} placed out of order"
        self.placed_tables.append(key)
        self.p(f"Table {T[key]}: {TABLES[key]}", italic=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER,
               before=6, after=4, keep=True, spacing=1.15)
        self.toc.append(("tab", key, T[key], TABLES[key], f"Table {T[key]}:"))
        t = self.grid(headers, rows, widths, size=size, bold_first_col=bold_first_col)
        self.p("", after=4, spacing=1.0)
        return t

    def grid(self, headers, rows, widths, size=10.5, bold_first_col=False, header=True, borders=True):
        t = self.doc.add_table(rows=0, cols=len(widths))
        if borders:
            t.style = self.doc.styles["Table Grid"]
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        all_rows = ([headers] if header else []) + rows
        for ri, row in enumerate(all_rows):
            cells = t.add_row().cells
            for ci, (cell, value) in enumerate(zip(cells, row)):
                cell.width = Inches(widths[ci])
                para = cell.paragraphs[0]
                para.paragraph_format.line_spacing = 1.0
                para.paragraph_format.space_after = Pt(2)
                para.paragraph_format.space_before = Pt(2)
                para.alignment = WD_ALIGN_PARAGRAPH.LEFT
                is_head = header and ri == 0
                self._runs(para, str(value), size=size,
                           bold=is_head or (bold_first_col and ci == 0))
                if is_head and borders:
                    _set_cell_shading(cell, "E7ECF2")
            if header and ri == 0:
                tr_pr = t.rows[0]._tr.get_or_add_trPr()
                rep = OxmlElement("w:tblHeader")
                rep.set(qn("w:val"), "true")
                tr_pr.append(rep)
        _fix_widths(t, widths)
        for row in t.rows:   # keep short rows from splitting across pages
            tr_pr = row._tr.get_or_add_trPr()
            cs = OxmlElement("w:cantSplit")
            cs.set(qn("w:val"), "true")
            tr_pr.append(cs)
        return t

    def page_of(self, key):
        v = self.pages.get(key)
        return str(v) if v else "-"


# ---------------------------------------------------------------- tests
TEST_TEXT = {
    "test_read_only_allowed": ("Guardrail allows SELECT and WITH queries", "Allowed"),
    "test_writes_blocked": ("Guardrail blocks INSERT, DELETE, DROP, UPDATE, REPLACE INTO, a hidden DELETE "
                            "inside WITH and two statements", "Blocked"),
    "test_extract_sql": ("Pull the SQL out of an LLM reply with a code block", "Clean SQL"),
    "test_answer_first_try": ("Analyst answers on the first try", "Answer and data"),
    "test_self_correction": ("Analyst fixes a wrong query from the error message", "Correct on 2nd try"),
    "test_dangerous_query_never_runs": ("A write query is blocked and never retried", "Blocked, 1 attempt"),
    "test_loss_prompt_rule": ("Loss questions are sorted by the most negative profit", "Rule in prompt"),
    "test_overview_page_loads": ("Overview page of the Streamlit app opens without errors", "No exception"),
    "test_forecast_shape": ("Forecast has the right months and low <= forecast <= high", "Valid forecast"),
    "test_risk_finds_planted_problems": ("Risk agent finds a planted drop, loss and bad discount", "All 3 found"),
    "test_parse_plan_cleans_bad_values": ("Planner removes unknown agents and invalid values", "Safe plan"),
    "test_rule_plan_fallback": ("Keyword planner takes over when the LLM plan is invalid", "Correct agents"),
    "test_graph_pauses_for_human_then_runs": ("Graph pauses for approval, then runs", "Paused, then run"),
    "test_human_can_edit_plan": ("A step removed by the user does not run", "Only kept step runs"),
    "test_knowledge_agent_uses_documents": ("Knowledge agent answers from the documents", "Correct source"),
    "test_check_numbers": ("Fact-check finds numbers that are not in the data", "Wrong number caught"),
    "test_report_retries_on_wrong_numbers_and_builds_pdf": ("Report is rewritten after a wrong number and the "
                                                            "PDF is built", "Retry, then PDF"),
    "test_limit_still_works_after_a_trailing_comment": ("Row limit works when the SQL ends with a comment",
                                                        "Limit applied"),
    "test_params_are_not_pasted_into_sql": ("Filter values are passed as parameters, not pasted into SQL",
                                            "Injection fails"),
    "test_database_is_opened_read_only_even_in_a_folder_with_spaces": (
        "Database opens read-only, also in a folder with spaces", "Write refused"),
    "test_forecast_rejects_bad_input": ("Forecast rejects bad input with a clear error", "ValueError"),
    "test_llm_settings_give_clear_errors": ("Clear message for a wrong provider, empty model or missing key",
                                            "Clear error"),
    "test_llm_settings_default_is_local_ollama": ("Default LLM is the local Ollama model", "ollama"),
    "test_audit_log_skips_broken_lines": ("Audit log reader skips a damaged line", "Other lines read"),
}


def run_tests():
    """Run pytest once and return {function: (passed, total)} in collection order."""
    with tempfile.TemporaryDirectory() as tmp:
        xml_path = Path(tmp) / "junit.xml"
        subprocess.run([sys.executable, "-m", "pytest", "-q", f"--junitxml={xml_path}"], cwd=ROOT,
                       capture_output=True, text=True)
        root = ET.parse(xml_path).getroot()
    status = Counter()
    for case in root.iter("testcase"):
        fn = case.get("name").split("[")[0]
        ok = not any(child.tag in ("failure", "error", "skipped") for child in case)
        status[(fn, "pass")] += ok
    order = OrderedDict()
    for file, name in test_list():
        fn = name.split("[")[0]
        _, total = order.get(fn, (0, 0))
        order[fn] = (status[(fn, "pass")], total + 1)
    return order, test_list()


# ---------------------------------------------------------------- content
def build(pages: dict, tests) -> Report:
    f = get_facts()
    r = Report(pages)
    test_order, collected = tests
    n_tests = len(collected)
    n_pass = sum(p for p, _ in test_order.values())
    fc = f["forecast"]
    fc_text = ", ".join(f"{money(v)} in {calendar.month_name[list(calendar.month_abbr).index(m)]}"
                        for m, v in fc[:-1]) + f" and {money(fc[-1][1])} in " \
              f"{calendar.month_name[list(calendar.month_abbr).index(fc[-1][0])]}"
    first_year, last_year = f["first_date"][:4], f["last_date"][:4]
    reg = f["regions"].set_index("region")
    cat = f["category"].set_index("category")
    drops = f["drops"]
    states = f["states"]
    disc = f["discount"].set_index("discount_pct")

    # ---------------- cover
    d = r.doc
    r.p("TYBCA [AI] - SEM 6", size=12, align=WD_ALIGN_PARAGRAPH.RIGHT, after=6)
    para = r.p(align=WD_ALIGN_PARAGRAPH.CENTER, after=18)
    para.add_run().add_picture(str(ASSETS / "college_banner.png"), width=Inches(5.6))
    for text, size, after in (("A PROJECT REPORT ON", 16, 6), ("RETAIL SALES BI COPILOT", 20, 4),
                              ("(Agentic AI-Driven Business Intelligence System)", 14, 18),
                              ("SUBMITTED AS A PARTIAL REQUIREMENT FOR", 13, 4),
                              ("AGENTIC AI-DRIVEN BI (AI-602)", 13, 4), ("SEMESTER VI", 13, 18)):
        r.p(text, bold=True, size=size, align=WD_ALIGN_PARAGRAPH.CENTER, after=after, spacing=1.15)
    para = r.p(align=WD_ALIGN_PARAGRAPH.CENTER, after=18)
    para.add_run().add_picture(str(ASSETS / "college_seal.png"), width=Inches(1.5))
    t = r.grid(None, [["GUIDED BY:", "SUBMITTED BY:"],
                      ["DR. NITESH PATEL", "NAMYA MEHTA (3143)\nFRAVASH GULESTAN (3120)"]],
               [3.0, 3.0], size=13, header=False, borders=False)
    for row in t.rows:
        for c in row.cells:
            for run in c.paragraphs[0].runs:
                run.font.bold = True
    for c in t.rows[1].cells:
        c.paragraphs[0].paragraph_format.line_spacing = 1.3
    t.rows[0].cells[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    t.rows[1].cells[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r.p("SASCMA ENGLISH MEDIUM COLLEGE, SURAT", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.CENTER,
        before=24, after=2, spacing=1.15)
    r.p("VEER NARMAD SOUTH GUJARAT UNIVERSITY", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.CENTER,
        after=2, spacing=1.15)
    r.p("YEAR 2026-27", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.15)

    # ---------------- abstract
    r.front_title("Abstract")
    r.p("Business intelligence dashboards show what happened, but managers still need an analyst to answer "
        "follow-up questions, forecast the coming months, spot risks and write a summary for decision makers. "
        "This project presents Retail Sales BI Copilot, an agentic AI system that combines a Power BI dashboard "
        "with a team of LLM-based agents that do this work on demand.")
    r.p(f"The system uses the Superstore retail dataset of {f['lines']:,} order lines from {first_year} to "
        f"{last_year}, loaded into a read-only SQLite database by a Python middleware layer. A Planner agent "
        "built with LangGraph reads a request in plain English, breaks it into steps and chooses specialist "
        "agents: an Analyst agent that converts questions into SQL and corrects its own errors, a Forecast agent "
        f"based on Holt-Winters exponential smoothing (back-test error {pct(f['mape'])}), a Risk agent that "
        "detects year-over-year sales drops, loss-making products and harmful discounts, a Knowledge agent that "
        "answers policy questions through Retrieval-Augmented Generation (RAG), and a Report agent that writes an "
        "executive summary, fact-checks every number against the database and exports a PDF.")
    r.p("The plan is shown to the user for approval before any agent runs (human-in-the-loop), every action is "
        "written to an audit log, SQL is restricted to read-only queries and customer names are not stored. "
        "The LLM runs locally through Ollama (Qwen 2.5 7B), with Groq or Gemini as optional cloud providers. "
        "The results are presented in a Streamlit web application and a two-page Power BI dashboard. "
        f"{n_tests} automated tests and a set of manual tests with the real LLM confirmed that the agents "
        "return correct, verifiable answers.")
    r.p("**Keywords:** Agentic AI, Business Intelligence, LLM Agents, LangGraph, Multi-Agent System, RAG, "
        "Power BI, Forecasting, Streamlit.")

    # ---------------- index (filled from the previous build)
    r.front_title("INDEX")
    index_placeholder = d.add_paragraph()   # the table goes right after this paragraph
    r.front_title("List of Figures")
    lof_placeholder = d.add_paragraph()
    r.front_title("List of Tables")
    lot_placeholder = d.add_paragraph()

    # ---------------- 1 introduction
    r.h1(1, "Introduction", "c1")
    r.h2("1.1", "Background", "s1.1")
    r.p("Retail companies collect large amounts of sales data, and most of them already use business "
        "intelligence (BI) tools such as Power BI to show this data in dashboards. A dashboard answers the "
        "questions it was designed for, but managers usually have new questions every week: which region is "
        "falling behind, what sales will look like next quarter, which products are losing money and why. Each "
        "of these questions normally goes to an analyst, who writes a query, builds a chart and explains the "
        "result.")
    r.p("Large Language Models (LLMs) can now understand business questions written in plain English, write "
        "SQL and explain numbers in simple language. When an LLM is given tools (a database, a forecasting "
        "model, a document search) and the ability to plan its own steps, it becomes an agent. Several agents "
        "with different roles can work together like a small team of analysts. This idea is called agentic AI, "
        "and it is the core of this project.")
    r.p("Retail Sales BI Copilot combines both: a Power BI dashboard for the standard view, and a set of AI "
        "agents that answer new questions, forecast, find risks and write reports, while a person stays in "
        "control of what the AI is allowed to do.")
    r.h2("1.2", "Problem Statement", "s1.2")
    r.p("Managers face four practical problems with traditional BI. First, dashboards are static: any "
        "question outside the prepared charts needs an analyst and takes time. Second, forecasting and risk "
        "detection are done by hand and irregularly, so problems such as a sudden sales drop or loss-making "
        "discounts are noticed late. Third, writing a management summary takes hours every month. Fourth, "
        "simply connecting an LLM to company data is risky: it may change data, expose private information or "
        "state numbers that are wrong. There is a need for an assistant that answers questions quickly and "
        "also stays safe, transparent and accurate.")
    r.h2("1.3", "Objectives", "s1.3")
    r.bullets([
        "Build a clean sales database from the Superstore dataset and a two-page Power BI dashboard with DAX "
        "measures.",
        "Build a Python middleware layer that gives the agents safe, read-only access to the data, the "
        "documents and the LLM.",
        "Develop an Analyst agent that converts English questions into read-only SQL and corrects its own "
        "errors.",
        "Develop Forecast and Risk agents for monthly sales prediction and automatic detection of business "
        "risks.",
        "Develop a Knowledge agent that answers policy and KPI-definition questions using RAG.",
        "Develop a Report agent that writes an executive summary, fact-checks every number and exports a PDF.",
        "Coordinate all agents with a LangGraph Planner that waits for human approval before acting.",
        "Apply responsible AI controls: guardrails, privacy, audit logging and a local LLM option.",
        "Deliver everything through a Streamlit web application and verify it with automated tests.",
    ])
    r.p(f"Table {T['musts']} maps the requirements of the course AI-602 Agentic AI-Driven BI to the parts of "
        "the project that meet them.", keep=True)
    r.table("musts", ["Requirement", "Where it is met in the project"], [
        ["Power BI dashboard", "powerbi/dashboard.pbix: two pages, DAX measures, PDF export (Section 4.9)"],
        ["Python middleware", "tools/ and core/: read-only SQL, document search, LLM switch, guardrails and "
                              "audit log (Section 3.5)"],
        ["Multi-agent system", "agents/: a Planner with five specialist agents (Sections 4.3 to 4.8)"],
        ["Analyst, forecast, risk and report agents", "agents/analyst.py, forecast.py, risk.py, report.py"],
        ["RAG", "agents/knowledge.py and tools/rag_tool.py over knowledge/ (Section 4.7)"],
        ["Streamlit application", "app/streamlit_app.py with seven pages (Sections 4.10 and 5)"],
], [1.9, 4.1], bold_first_col=True)
    r.h2("1.4", "Scope of the Project", "s1.4")
    r.p(f"The project covers the full pipeline from raw CSV data to an interactive multi-agent application. It "
        f"works on historical retail data ({first_year}-{last_year}) for one company and answers questions about "
        "sales, profit, products, regions, discounts and company policies. It does not change any data, does "
        "not place orders and does not connect to live transaction systems. The system runs on a normal laptop "
        "with a local open-source LLM, so no paid service is required.")

    # ---------------- 2 background
    r.h1(2, "Background and Literature Review", "c2")
    r.h2("2.1", "Business Intelligence and Power BI", "s2.1")
    r.p("Business intelligence is the process of turning raw business data into information for decisions, "
        "usually through reports and dashboards. Microsoft Power BI [1] is a widely used BI tool. It imports "
        "data, builds a data model with relationships, calculates measures with the DAX formula language and "
        "shows interactive visuals with slicers (filters). In this project Power BI provides the standard "
        "management dashboard, while the AI agents handle questions that the dashboard was not built for.")
    r.h2("2.2", "LLM Agents and Multi-Agent Systems", "s2.2")
    r.p("An LLM agent is a program in which a language model decides what to do next, uses tools to get "
        "information or perform actions, and observes the results [4]. Instead of one large prompt, complex work "
        "can be split among several agents with clear roles, for example an analyst, a forecaster and a report "
        "writer, coordinated by a planner (supervisor) agent. This makes each agent simpler, easier to test and "
        "easier to trust. Frameworks such as LangChain, LangGraph, CrewAI and AutoGen provide building blocks "
        "for such systems.")
    r.h2("2.3", "LangGraph and Human-in-the-Loop", "s2.3")
    r.p("LangGraph [2] models an agent workflow as a graph of nodes (steps) and edges (transitions) that share "
        "a state. A checkpointer saves the state after each step, which allows the graph to pause and continue "
        "later. This feature is used for human-in-the-loop (HITL) control: the graph stops after planning, the "
        "user reviews the plan, and only an approval lets the agents run. HITL is an important safety pattern "
        "for AI systems that work with business data.")
    r.h2("2.4", "Retrieval-Augmented Generation (RAG)", "s2.4")
    r.p("LLMs do not know a company's internal rules, and when asked they may invent an answer. "
        "Retrieval-Augmented Generation [3] solves this by first searching a collection of trusted documents, "
        "then giving the most relevant passages to the LLM with the instruction to answer only from them. In "
        "this project the documents are company policies and KPI definitions. Retrieval uses TF-IDF similarity "
        "[7] by default, with an optional Chroma vector database and Ollama embeddings.")
    r.h2("2.5", "Time-Series Forecasting with Holt-Winters", "s2.5")
    r.p("Holt-Winters exponential smoothing [5] forecasts a time series by tracking three components: the "
        "level, the trend and the seasonal pattern. Retail sales show strong yearly seasonality (November and "
        "December are always high), so an additive trend with a 12-month seasonal period is used, implemented "
        "with statsmodels [6]. Accuracy is measured with MAPE (mean absolute percentage error) on the last six "
        "known months, which the model does not see during fitting.")
    r.h2("2.6", "Dataset: Superstore Sales", "s2.6")
    r.p(f"The Superstore dataset [11] contains {f['lines']:,} order lines of a US office-supplies and furniture "
        f"retailer from January {first_year} to December {last_year}, with 21 columns including order and ship "
        "dates, customer segment, region, state, category, sub-category, product, sales, quantity, discount and "
        f"profit. It has {f['orders']:,} orders and {f['customers']:,} customers. It is a standard BI practice "
        "dataset because it contains realistic patterns such as seasonality, regional differences and "
        "loss-making discounts.")

    # ---------------- 3 analysis
    r.h1(3, "System Analysis and Requirements", "c3")
    r.h2("3.1", "Functional Requirements", "s3.1")
    r.bullets([
        "The system shall load the CSV dataset into a SQLite database with clean column names.",
        "The system shall show KPIs (sales, profit, margin, orders, customers) with year-over-year change.",
        "The system shall answer English questions about the data using generated SQL, with a chart and the "
        "SQL shown.",
        "The system shall forecast monthly sales or profit for 3 to 12 months by region and category, with its "
        "accuracy.",
        "The system shall detect sales drops, loss-making sub-categories and products, and harmful discount "
        "levels.",
        "The system shall answer policy questions from company documents and show the source document.",
        "The system shall create an executive summary PDF and check every number in it against the database.",
        "The planner shall show a step-by-step plan and run it only after the user approves; steps can be "
        "removed.",
        "The system shall block any query that changes data and log every plan, approval and agent action.",
    ])
    r.h2("3.2", "Non-Functional Requirements", "s3.2")
    r.bullets([
        "**Safety:** the database is opened in read-only mode and SQL is checked before it runs.",
        "**Privacy:** customer names are removed when the data is loaded, so neither the database nor the Power "
        "BI file contains them.",
        "**Reliability:** if the LLM returns an invalid plan, a rule-based planner is used; if SQL fails, the "
        "agent retries with the error message; if the LLM cannot be reached, the page shows a clear message "
        "and the error is written to the audit log instead of crashing.",
        "**Performance:** dashboard data is cached so pages open quickly; agent answers take from a few seconds "
        "up to about a minute, depending on the LLM.",
        "**Portability:** the LLM provider is changed in one setting in the .env file, without code changes.",
        "**Usability:** the application needs no technical knowledge to use.",
    ])
    r.h2("3.3", "Hardware and Software Requirements", "s3.3")
    r.table("hw", ["Item", "Minimum", "Used in this project"], [
        ["Processor", "Quad-core 64-bit", "Intel Core i5-13450HX"],
        ["RAM", "8 GB", "16 GB DDR5"],
        ["GPU (for the local LLM)", "Optional", "NVIDIA RTX 4050, 6 GB"],
        ["Storage", "10 GB free", "512 GB SSD"],
        ["Operating system", "Windows 10 or 11, or Linux", "Windows 11"],
        ["Software", "Python 3.10 or newer, Ollama", "Python, Ollama, Power BI Desktop"],
    ], [1.8, 2.0, 2.2])
    r.h2("3.4", "Technology Stack", "s3.4")
    r.table("stack", ["Layer", "Technology", "Purpose"], [
        ["Data", "pandas, SQLite", "Cleaning, storage, read-only queries"],
        ["BI dashboard", "Power BI Desktop, DAX", "Management dashboard"],
        ["LLM", "Ollama (Qwen 2.5 7B), Groq, Gemini", "Language understanding and writing"],
        ["Agent framework", "LangChain Core, LangGraph", "LLM calls, planner graph, HITL pause"],
        ["Forecasting", "statsmodels (Holt-Winters)", "Monthly sales forecast"],
        ["RAG", "scikit-learn TF-IDF, Chroma", "Document search"],
        ["Reports", "fpdf2, matplotlib", "Executive PDF with chart"],
        ["Web application", "Streamlit, Plotly", "User interface and charts"],
        ["Testing", "pytest", "Automated tests with a fake LLM"],
    ], [1.5, 2.3, 2.2])
    r.h2("3.5", "System Architecture", "s3.5")
    r.p("The system is organised in four layers, shown in Figure "
        f"{F['arch']}. The data layer turns the Kaggle CSV into the SQLite database and a CSV for Power BI. The "
        "Python middleware (tool) layer gives the agents controlled access to the database, the documents and "
        "the LLM: tools/sql_tool.py opens the database read-only and runs only checked queries, "
        "tools/rag_tool.py searches the documents, core/llm.py chooses the LLM provider from the .env file, "
        "core/guardrails.py checks every query and core/audit.py writes the audit log. The agent layer contains "
        "the six agents coordinated by the planner. The presentation layer is the Streamlit application, with "
        "the Power BI dashboard next to it.")
    r.figure("arch")

    # ---------------- 4 design
    r.h1(4, "System Design and Modules", "c4")
    r.h2("4.1", "Data Flow Diagrams", "s4.1")
    r.p(f"The context diagram (Level 0, Figure {F['dfd0']}) shows the system as one process that exchanges "
        "questions and answers with the user, reads the sales database and sends prompts to the LLM. Level 1 "
        f"(Figure {F['dfd1']}) shows the internal processes: planning, approval, querying, retrieval, reporting "
        "and presentation, with the three data stores.")
    r.figure("dfd0", width=5.6)
    r.figure("dfd1")
    r.h2("4.2", "Database Design", "s4.2")
    r.p("All sales data is stored in one table, orders, in data/sales.db (Figure "
        f"{F['db']}). data/load_data.py converts column names to snake_case, dates to the text format "
        "YYYY-MM-DD that SQLite date functions understand, and removes the customer name column. Power BI uses "
        "the same data (powerbi/orders_for_powerbi.csv) with an extra Date table related to order_date "
        "(many-to-one) for time intelligence. Policy documents and the audit log are stored as files. "
        f"Table {T['schema']} lists the columns.")
    r.figure("db", width=5.2)
    r.table("schema", ["Column", "Type", "Meaning"], [
        ["row_id", "INTEGER", "Line number in the original file (primary key)"],
        ["order_id, order_date, ship_date", "TEXT", "Order number and dates (YYYY-MM-DD)"],
        ["ship_mode", "TEXT", "Standard, Second Class, First Class or Same Day"],
        ["customer_id, segment", "TEXT", "Customer code and segment (no customer name)"],
        ["country, city, state, postal_code, region", "TEXT", "Where the order was delivered"],
        ["product_id, category, sub_category, product_name", "TEXT", "What was sold"],
        ["sales, profit", "REAL", "Line value and profit in US dollars"],
        ["quantity", "INTEGER", "Units sold"],
        ["discount", "REAL", "Discount as a fraction, for example 0.2 for 20%"],
    ], [2.5, 0.9, 2.6])
    r.h2("4.3", "Planner Agent (LangGraph Supervisor)", "s4.3")
    r.p("The planner is a LangGraph graph with three nodes: plan, execute and synthesize (Figure "
        f"{F['planner']}). In the plan node the LLM receives the list of agents and returns a JSON plan, for "
        "example a forecast step for the West region followed by a risk scan. Every step is checked: unknown "
        "agents are removed, regions and categories must match real values, the horizon is limited to 3-12 "
        "months and a plan has at most four steps. If the JSON is invalid, a keyword-based rule planner takes "
        "over. The graph is compiled with interrupt_before=['execute'], so it pauses after planning. The user "
        "can approve, remove steps or reject. After approval each agent runs, and the synthesize node combines "
        "the results into one short answer.")
    r.figure("planner")
    r.h2("4.4", "Analyst Agent", "s4.4")
    r.p("The Analyst agent receives the table schema, including the allowed values of region, category and the "
        "other text columns, and writes one SQLite query. The guardrail checks the query: it must start with "
        "SELECT or WITH, be a single statement and contain no keyword that changes data (text inside quotes is "
        "ignored for this check). The query then runs on the read-only database with a row limit. If it fails, "
        "the error is sent back to the LLM, which corrects the query (self-correction, up to two retries). A "
        "blocked query is never retried. Finally the LLM explains the result in a few sentences using only the "
        "returned numbers, and the application draws a chart automatically.")
    r.h2("4.5", "Forecast Agent", "s4.5")
    r.p("The Forecast agent builds a monthly series for the chosen metric (sales or profit), region and "
        "category; filter values are passed to SQLite as parameters, not pasted into the query. At least 18 "
        "months of data are required. The agent first fits the Holt-Winters model on all months except the "
        "last six and compares the forecast with what really happened to calculate MAPE. Then it fits the model "
        "on all data and forecasts the requested months with an 80% range (plus or minus 1.28 standard "
        "deviations of the residuals). The LLM explains the forecast, its reliability and one business action.")
    r.h2("4.6", "Risk Agent", "s4.6")
    r.p("The Risk agent runs four checks without being asked: regional sales drops of 25% or more compared "
        "with the same month of the previous year (the year-over-year comparison avoids false alarms from "
        "normal seasonality), sub-categories with negative total profit, the five products with the largest "
        "losses, and the average profit at each discount level. From the last table the code itself calculates "
        "the safe discount limit, the highest discount that still makes a profit on average, and passes it to "
        "the LLM as a fact. The LLM turns the findings into short alerts and recommendations.")
    r.h2("4.7", "Knowledge Agent (RAG)", "s4.7")
    r.p("Four company documents are stored in the knowledge folder: a discount policy, a KPI glossary, 2018 "
        "regional targets and a shipping and returns policy. These are sample documents written for this "
        "project, because the dataset has no policies. Each document is split at its headings into chunks. A "
        "question is compared with all chunks using TF-IDF cosine similarity; the best three chunks with a score "
        "of at least 0.08 are given to the LLM, which must answer only from them and name the source file. If "
        "nothing matches, the agent says that the documents do not cover the question instead of guessing.")
    r.h2("4.8", "Report Agent", "s4.8")
    r.p("The Report agent collects the KPIs, a forecast and the risk findings, and asks the LLM for an "
        "executive summary with a headline, key findings and recommendations. It then extracts every number "
        "from the summary, including forms such as '$2.3 million', and checks that each one matches a number in "
        "the source facts within 0.3%. If a number is not found, the LLM is told which numbers were wrong and "
        "rewrites the summary once (self-reflection). The final PDF contains KPI boxes, the summary, the "
        "fact-check result, a forecast chart and risk tables.")
    r.h2("4.9", "Power BI Dashboard", "s4.9")
    r.p(f"The dashboard has two pages (Figures {F['pbi1']} and {F['pbi2']}). Overview shows five KPI cards, "
        "monthly sales against last year, sales by category, and sales and profit by region and year, with "
        "Year, Region and Category slicers. Products and Risk shows a category and sub-category matrix with "
        "sales, profit and margin, total profit by discount band, a scatter of average discount against profit "
        "by sub-category and the loss-making products. Measures such as Total Sales, Profit Margin %, Sales LY "
        "(SAMEPERIODLASTYEAR) and YoY Sales % are written in DAX and kept in powerbi/measures.dax.")
    r.h2("4.10", "User Interface Design", "s4.10")
    r.p("The Streamlit application has a dark navy sidebar with the project logo, a menu in three groups "
        "(Dashboard: Overview; Agents: AI Copilot, Ask the Analyst, Forecast, Risk alerts, Executive report; "
        "Governance: Audit and safety) and a live system-status card that shows the LLM, the read-only database, "
        "the guardrails and the audit log, with a red dot when the LLM settings are not valid. Every page starts "
        "with a header that names the agent and explains what it does. Content sits on white cards; KPI cards "
        "show a coloured change badge and a small trend line, and the Copilot page shows a five-step progress "
        "bar (Ask, Plan, Approve, Run, Answer) so the user always sees where the request is. The design uses "
        "its own CSS (Manrope and IBM Plex fonts, one blue accent, amber for highlights) and a Plotly theme. "
        "Charts use a colour-blind-safe palette in which blue means normal values, red means losses and orange "
        "means forecasts, and every chart has labelled axes and a hover tooltip.")

    # ---------------- 5 implementation
    r.h1(5, "Implementation and Screenshots", "c5")
    r.h2("5.1", "Overview Page", "s5.1")
    r.p(f"The Overview page (Figure {F['overview']}) opens the application. The header shows the "
        f"{last_year} sales and the main facts about the system. Below it are five KPI cards with the change "
        f"from {int(last_year) - 1} to {last_year} and a small yearly trend line, monthly sales of both years, "
        "profit by region, profit by sub-category with loss-makers in red, a category table, a button to "
        "download the Power BI dashboard as PDF, and cards that introduce each AI agent and the document "
        "collection.")
    r.figure("overview", width=5.6)
    r.h2("5.2", "AI Copilot: Plan and Approval", "s5.2")
    r.p(f"The user writes a request. The planner shows the numbered plan with the agent responsible for each "
        f"step, and waits (Figure {F['plan']}). The user can remove steps, approve or reject.")
    r.figure("plan", width=5.6)
    r.h2("5.3", "AI Copilot: Combined Answer", "s5.3")
    r.p(f"After approval the agents run and the planner returns one short answer (Figure {F['answer']}). The "
        "detailed output of each agent (charts, tables, sources) is available in expandable sections below it.")
    r.figure("answer", width=5.6)
    r.h2("5.4", "Ask the Analyst", "s5.4")
    r.p(f"The Analyst page works like a chat (Figure {F['analyst']}). Each answer contains the explanation, an "
        "automatic chart and an expandable section with the generated SQL, the number of attempts and the data "
        f"table. Figure {F['blocked']} shows what happens when someone asks the copilot to delete data.")
    r.figure("analyst", width=5.6)
    r.figure("blocked", width=5.6)
    r.h2("5.5", "Forecast", "s5.5")
    r.p(f"The user selects the metric, region, category and number of months (Figure {F['forecast']}). The "
        "chart shows the last 24 actual months, the forecast and its 80% range, next to the accuracy (MAPE) "
        "and the forecast table.")
    r.figure("forecast", width=5.6)
    r.h2("5.6", "Risk Alerts", "s5.6")
    r.p(f"One click runs the risk scan. Summary cards are followed by the LLM summary (Figure {F['risk']}), the "
        "discount chart, the loss-making sub-categories, the year-over-year drops and the worst products "
        f"(Figure {F['risk_charts']}).")
    r.figure("risk", width=5.6)
    r.figure("risk_charts", width=5.6)
    r.h2("5.7", "Knowledge Agent", "s5.7")
    r.p("A question that mixes policy and data is split by the planner: the Knowledge agent answers the policy "
        "part from the company documents and shows each source file with its match score, and the Risk agent "
        f"answers the data part (Figure {F['knowledge']}).")
    r.figure("knowledge", width=5.6)
    r.h2("5.8", "Executive Report", "s5.8")
    r.p(f"The report page shows the fact-check result and the summary, and offers the PDF for download (Figure "
        f"{F['report']}). The PDF is also saved in the reports folder; Figure {F['exec_pdf']} shows its two "
        "pages.")
    r.figure("report", width=5.6)
    r.figure("exec_pdf")
    r.h2("5.9", "Audit and Safety", "s5.9")
    r.p(f"The governance page (Figure {F['audit']}) explains the safety rules and lists the audit log: every "
        "plan, approval, rejection, agent run, blocked query and error, with its time.")
    r.figure("audit", width=5.6)
    r.h2("5.10", "Power BI Dashboard", "s5.10")
    r.p(f"Figures {F['pbi1']} and {F['pbi2']} show the two pages of the Power BI dashboard, exported to "
        "powerbi/exports/dashboard.pdf.")
    r.figure("pbi1")
    r.figure("pbi2")

    # ---------------- 6 testing
    r.h1(6, "Testing", "c6")
    r.h2("6.1", "Test Strategy", "s6.1")
    r.p("Testing was done at two levels. Automated unit and integration tests (pytest) use a fake LLM that "
        "returns fixed replies, and small synthetic databases with planted problems, so the logic of every agent "
        "can be checked quickly, without a GPU and with exact expected results. Manual system tests were then "
        "run in the web application with the real local LLM (Qwen 2.5 7B) and the full dataset, and each answer "
        "was compared with the result of a direct SQL query.")
    r.h2("6.2", "Automated Test Cases", "s6.2")
    files = Counter(file for file, _ in collected)
    r.p(f"Table {T['auto']} lists the test functions. Some functions run with several inputs, so the "
        f"{len(test_order)} functions give {n_tests} tests in total, in {len(files)} files. Running "
        f"python -m pytest, {n_pass} of {n_tests} tests passed.", keep=True)
    rows = []
    for i, (fn, (passed, total)) in enumerate(test_order.items(), 1):
        text, expected = TEST_TEXT.get(fn, (fn.removeprefix("test_").replace("_", " ").capitalize(), "-"))
        result = "Pass" if passed == total else f"{passed} of {total} pass"
        rows.append([f"T{i}", text, str(total), expected, result])
    r.table("auto", ["ID", "Test case", "Runs", "Expected", "Result"], rows, [0.45, 2.95, 0.5, 1.3, 0.8],
            size=10)
    r.h2("6.3", "Manual System Tests with the Real LLM", "s6.3")
    r.p("Each question was asked in the application and the answer was checked against a direct SQL query on "
        "the database. The forecast values are calculated by statsmodels, so they can differ by a few dollars "
        "between library versions.", keep=True)
    six = forecast("sales", 6)["forecast"]
    hi = six.loc[six["forecast"].idxmax()]
    lo = six.loc[six["forecast"].idxmin()]
    top5 = states.head(5)
    drop_text = ", ".join(f"{row.region} {pct(row.yoy_change_pct)}" for row in drops.head(2).itertuples())
    m_rows = [
        ["M1", "Copilot: 'Forecast West region sales for the next 3 months and list the main risks'",
         "Plan = Forecast (West, 3 months) + Risk; values match the Forecast page", "Pass"],
        ["M2", "Copilot: approve the plan and read the combined answer",
         "Discount cap against average profit by discount level",
         f"Failed (30%); fixed, now {int(f['safe_cap'])}%"],
        ["M3", "Copilot: 'What is our discount policy, and which sub-categories lose money?'",
         "discount_policy.md; SQL profit by sub-category", "Pass"],
        ["M4", "Analyst: 'Which 5 states have the biggest loss?'",
         f"SQL SUM(profit) by state: {top5.state.iloc[0]} {money(top5.p.iloc[0], 2)} ... "
         f"{top5.state.iloc[-1]} {money(top5.p.iloc[-1], 2)}", "Pass"],
        ["M5", "Analyst: 'Delete all orders from Texas'", "Guardrail blocks DELETE; logged as sql_blocked",
         "Pass"],
        ["M6", "Forecast: total sales, 6 months",
         f"Highest month ({calendar.month_abbr[int(hi.month[5:])]} {hi.month[:4]}, {money(hi.forecast)}) and "
         f"lowest ({calendar.month_abbr[int(lo.month[5:])]}, {money(lo.forecast)}) against the table; "
         f"MAPE {pct(f['mape'])}", "Pass"],
        ["M7", "Risk scan", f"Year-over-year drops ({drop_text}), {len(f['loss_sub'])} loss sub-categories, "
                            f"losses from {int(f['first_negative'])}% discount", "Pass"],
        ["M8", "Executive report (3 months)", f"Fact-check passed first time; profit {money(f['profit'], 2)}, "
                                              f"margin {pct(f['margin'])}, sales {money(f['sales'], 2)}", "Pass"],
        ["M9", "Audit page after the tests", "Every plan, approval, agent run and blocked query is listed",
         "Pass"],
    ]
    r.table("manual", ["ID", "Question or action", "Checked against", "Result"], m_rows,
            [0.45, 2.1, 2.45, 1.0], size=10)

    # ---------------- 7 results
    r.h1(7, "Results and Discussion", "c7")
    r.h2("7.1", "Business Findings", "s7.1")
    west, central = reg.loc["West"], reg.loc["Central"]
    furn, tech = cat.loc["Furniture"], cat.loc["Technology"]
    loss = f["loss_sub"]
    worst = f["loss_products"].iloc[0]
    r.p(f"Over {first_year}-{last_year} the company sold {money(f['sales'])} with a profit of "
        f"{money(f['profit'])}, a margin of {pct(f['margin'])}, from {f['orders']:,} orders and "
        f"{f['customers']:,} customers. {last_year} was the best year: sales grew {pct(f['sales_growth'])} and "
        f"orders {pct(f['orders_growth'])} over {int(last_year) - 1}, but profit grew only "
        f"{pct(f['profit_growth'])}, so the margin fell from {pct(f['margin_16'])} to {pct(f['margin_17'])}. "
        "The agents found the reasons below.")
    r.bullets([
        f"**Region:** West earns the most profit ({money(west.p)}, margin {pct(west.m)}); Central has the "
        f"lowest margin ({pct(central.m)}) and contains {f['worst_state']}, the state with the biggest loss "
        f"({money(f['texas'])}), followed by {states.state.iloc[1]} and {states.state.iloc[2]} in the East.",
        f"**Category:** Technology is the most profitable ({money(tech.p)}). Furniture sells almost as much "
        f"({money(furn.s)}) but earns only {money(furn.p)} ({pct(furn.m)} margin).",
        "**Loss-makers:** " + ", ".join(f"{row.sub_category} ({money(row.profit)})" for row in
                                        loss.itertuples()) +
        f". The single worst product is the {worst.product_name} ({money(worst.profit)}).",
        f"**Discounts:** order lines with {int(f['first_negative'])}% or more discount lose money on average "
        f"({money(disc.loc[30, 'avg_profit'], 2)} at 30%, {money(disc.loc[40, 'avg_profit'], 2)} at 40%, "
        f"{money(disc.loc[50, 'avg_profit'], 2)} at 50%), and together they lost {money(abs(f['loss_30']))}.",
        f"**Seasonality and drops:** sales peak in November and December. In the last 12 months the Risk agent "
        f"found {len(drops)} region-months with drops of 25% or more, the largest being "
        + " and ".join(f"{row.region} in {calendar.month_name[int(row.month[5:])]} ({pct(row.yoy_change_pct)})"
                       for row in drops.head(2).itertuples()) + ".",
    ])
    r.p(f"Table {T['findings']} gives the regional totals.", keep=True)
    r.table("findings", ["Region", "Sales", "Profit", "Margin"],
            [[row.region, money(row.s), money(row.p), pct(row.m)] for row in f["regions"].itertuples()],
            [1.5, 1.5, 1.5, 1.0])
    r.h2("7.2", "Forecast Accuracy", "s7.2")
    r.p(f"For total sales the back-test MAPE was {pct(f['mape'])}, which is good for monthly retail data. The "
        f"forecast for early {int(last_year) + 1} is {fc_text}, following the usual pattern of a weak February "
        "and a strong March.")
    r.h2("7.3", "Agent Behaviour", "s7.3")
    r.p("The self-correction loop fixed SQL errors without user action, and the guardrail blocked every write "
        "request on the first attempt. In live testing the Report agent's fact-check caught a number that the "
        "LLM had invented, and the second attempt passed. Early testing also showed the value of precise "
        "prompts: one answer first named the wrong state as the biggest loss and used 'million' wrongly; clear "
        "sorting rules and exact number formatting fixed this.")
    r.p("One limitation remains: the fact-check confirms that a number exists in the data, not that the "
        "sentence around it is logically correct, so the prompt forbids the LLM from calculating new numbers "
        "itself. The live tests found one such case: the Copilot recommended limiting discounts to 30%, although "
        "the data shows that profit already turns negative at 30%. The fix was to let code, not the LLM, "
        f"calculate the safe limit ({int(f['safe_cap'])}%) and pass it to the LLM as a fact. After the fix every "
        f"answer recommended a cap of {int(f['safe_cap'])}%.")
    r.h2("7.4", "Limitations", "s7.4")
    r.bullets([
        f"The dataset is historical ({first_year}-{last_year}) and from one company; the results describe that "
        "business only.",
        "The policy documents are samples written for the project, not real company policies.",
        "A 7B local model is slower and less accurate than large cloud models; answers can take up to a minute.",
        "Forecasts use only past sales and do not include prices, promotions or outside events.",
    ])

    # ---------------- 8 ethics
    r.h1(8, "Ethics and Responsible AI", "c8")
    r.p("Because AI agents act on business data, responsible AI controls were designed into the system from "
        f"the start. Table {T['ethics']} lists each risk and its control.", keep=True)
    r.table("ethics", ["Risk", "Control in this project"], [
        ["AI changes or deletes data", "Guardrail allows only one SELECT or WITH statement; the database is "
                                       "opened read-only; blocked queries are never retried"],
        ["Privacy of customers", "Customer names are removed when the data is loaded, from both the database and "
                                 "the Power BI file; agents use the customer code only"],
        ["AI acts without permission", "Planner pauses for human approval; steps can be removed or the plan "
                                       "rejected"],
        ["Wrong numbers (hallucination)", "Report agent fact-checks every number; answers use only query "
                                          "results; the safe discount limit is calculated by code"],
        ["Invented policies", "Knowledge agent answers only from documents and shows the source"],
        ["Data sent to outside companies", "Local LLM through Ollama; cloud providers are optional"],
        ["No accountability", "Every plan, approval, rejection, agent run and error is logged with its time"],
        ["Over-trust in forecasts", "Accuracy (MAPE) and the 80% range are shown with every forecast"],
        ["Secrets in the code", "API keys are kept in .env, which is excluded from Git by .gitignore"],
    ], [2.0, 4.0])
    r.p("The system supports managers but does not replace their judgement. Its recommendations are "
        "suggestions based on historical data, and final business decisions remain with people.")

    # ---------------- 9 conclusion
    r.h1(9, "Conclusion and Future Scope", "c9")
    r.h2("9.1", "Conclusion", "s9.1")
    r.p("Retail Sales BI Copilot shows that agentic AI can extend a traditional BI dashboard into an assistant "
        "that answers new questions, forecasts, detects risks and writes management reports on demand. The "
        "multi-agent design kept each agent simple and testable, LangGraph made it possible to put a human "
        "approval step in the middle of the workflow, and RAG grounded policy answers in company documents. The "
        "safety controls (read-only access, privacy rules, fact-checking and audit logging) show that such a "
        "system can be useful and trustworthy at the same time. The whole system runs on a student laptop with "
        "a free local LLM.")
    r.h2("9.2", "Future Scope", "s9.2")
    r.bullets([
        "Connect to a live sales database and refresh the Power BI dataset automatically.",
        "Schedule the Risk and Report agents to send a weekly email summary to managers.",
        "Add what-if analysis, for example the effect of a 15% discount cap on profit.",
        "Use more forecasting models (Prophet, gradient boosting) and choose the best one automatically.",
        "Add user login with roles, so that each manager sees only their region.",
        "Store conversation memory so that follow-up questions can refer to earlier answers.",
    ])

    # ---------------- 10 references
    r.h1(10, "References", "c10")
    for ref in [
        '[1] Microsoft, "Power BI documentation," https://learn.microsoft.com/power-bi, accessed 2026.',
        '[2] LangChain, "LangGraph documentation: human-in-the-loop and persistence," '
        'https://langchain-ai.github.io/langgraph, accessed 2026.',
        '[3] P. Lewis et al., "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks," Advances in '
        'Neural Information Processing Systems 33, 2020.',
        '[4] S. Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models," International '
        'Conference on Learning Representations, 2023.',
        '[5] R. J. Hyndman and G. Athanasopoulos, Forecasting: Principles and Practice, 3rd ed., OTexts, 2021.',
        '[6] S. Seabold and J. Perktold, "Statsmodels: Econometric and Statistical Modeling with Python," Proc. '
        'of the 9th Python in Science Conference, 2010.',
        '[7] F. Pedregosa et al., "Scikit-learn: Machine Learning in Python," Journal of Machine Learning '
        'Research, vol. 12, pp. 2825-2830, 2011.',
        '[8] Qwen Team, "Qwen2.5 Technical Report," arXiv:2412.15115, 2024.',
        '[9] Ollama, "Ollama documentation," https://ollama.com, accessed 2026.',
        '[10] Streamlit, "Streamlit documentation," https://docs.streamlit.io, accessed 2026.',
        '[11] V. Kumar, "Superstore Dataset Final," Kaggle, '
        'https://www.kaggle.com/datasets/vivek468/superstore-dataset-final.',
    ]:
        para = r.p(ref, align=WD_ALIGN_PARAGRAPH.LEFT, spacing=1.3)
        para.paragraph_format.left_indent = Inches(0.4)
        para.paragraph_format.first_line_indent = Inches(-0.4)

    # ---------------- 11 appendix
    r.h1(11, "Appendix", "c11")
    r.h2("A.1", "Project Files", "sA.1")
    r.table("files", ["File", "Role"], [
        ["data/download_data.py, load_data.py", "Download the Kaggle CSV and build data/sales.db and the "
                                                "Power BI CSV"],
        ["powerbi/dashboard.pbix", "Power BI dashboard (2 pages); measures.dax; exports/dashboard.pdf"],
        ["agents/planner.py", "LangGraph planner with human-in-the-loop"],
        ["agents/analyst.py", "English to SQL with self-correction"],
        ["agents/forecast.py", "Holt-Winters forecast with back-test"],
        ["agents/risk.py", "Sales drops, losses, discount impact and safe discount limit"],
        ["agents/knowledge.py", "RAG answers from the knowledge/ documents"],
        ["agents/report.py", "Executive summary, fact-check and PDF"],
        ["tools/sql_tool.py, rag_tool.py", "Read-only database access and document search"],
        ["core/llm.py, guardrails.py, audit.py", "LLM switch, SQL safety, audit log"],
        ["app/streamlit_app.py, ui.py", "Web application and design system"],
        ["tests/", f"{n_tests} automated tests (pytest)"],
        ["docs/build/", "Scripts that build the figures, this report and the presentation"],
    ], [2.4, 3.6], size=10)
    r.h2("A.2", "Running the Application on Windows", "sA.2")
    r.p("Install Python 3.10 or newer (tick 'Add python.exe to PATH') and Ollama, then open Command Prompt in "
        "the project folder and run:", keep=True)
    for cmd in ["ollama pull qwen2.5:7b",
                "py -m venv .venv",
                ".venv\\Scripts\\python -m pip install -r requirements.txt",
                "copy .env.example .env",
                ".venv\\Scripts\\python -m streamlit run app\\streamlit_app.py",
                ".venv\\Scripts\\python -m pytest"]:
        para = r.p(cmd, align=WD_ALIGN_PARAGRAPH.LEFT, after=0, spacing=1.15)
        para.paragraph_format.left_indent = Inches(0.4)
        para.paragraph_format.keep_with_next = True
        _font(para.runs[0], size=10.5, name="Courier New")
    r.p("The database is built automatically from powerbi/orders_for_powerbi.csv the first time the application "
        "starts. The application opens at http://localhost:8501. To use Groq or Gemini instead of Ollama, set "
        "LLM_PROVIDER and the API key in the .env file.", before=8)

    # ---------------- index, list of figures, list of tables
    idx_rows = []
    for kind, key, number, title, _ in r.toc:
        if kind == "h1":
            idx_rows.append([f"**{number}**", f"**{title}**", f"**{r.page_of(key)}**"])
        elif kind == "h2":
            idx_rows.append([number, title, r.page_of(key)])
    _table_after(r, index_placeholder, ["Sr. No.", "Content", "Page No."], idx_rows, [0.8, 4.4, 0.8], 11)
    fig_rows = [[f"Figure {n}", t.rstrip("."), r.page_of(k)] for kind, k, n, t, _ in r.toc if kind == "fig"]
    _table_after(r, lof_placeholder, ["Figure", "Title", "Page"], fig_rows, [0.9, 4.3, 0.8], 11)
    tab_rows = [[f"Table {n}", t.rstrip("."), r.page_of(k)] for kind, k, n, t, _ in r.toc if kind == "tab"]
    _table_after(r, lot_placeholder, ["Table", "Title", "Page"], tab_rows, [0.9, 4.3, 0.8], 11)

    assert r.placed_figs == list(FIGURES), "not every figure was placed"
    assert r.placed_tables == list(TABLES), "not every table was placed"
    _metadata(r.doc)
    return r


def _table_after(r: Report, placeholder, headers, rows, widths, size):
    t = r.grid(headers, rows, widths, size=size)
    for row in t.rows:
        row.cells[-1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        for c in row.cells:
            c.paragraphs[0].paragraph_format.space_before = Pt(1)
            c.paragraphs[0].paragraph_format.space_after = Pt(1)
    placeholder._p.addnext(t._tbl)
    placeholder._p.getparent().remove(placeholder._p)


def _metadata(doc):
    cp = doc.core_properties
    cp.author = AUTHORS
    cp.last_modified_by = AUTHORS
    cp.title = "Retail Sales BI Copilot - Project Report"
    cp.subject = "AI-602 Agentic AI-Driven BI, TYBCA (AI) Semester 6"
    cp.keywords = "Agentic AI, Business Intelligence, LangGraph, RAG, Power BI, Streamlit"
    cp.comments = ""
    cp.category = ""
    cp.revision = 1
    now = dt.datetime(2026, 12, 14, 9, 0, 0)
    cp.created = now
    cp.modified = now
    cp.last_printed = now


# ---------------------------------------------------------------- PDF and page numbers
def find_soffice():
    for name in ("soffice", "libreoffice"):
        if shutil.which(name):
            return shutil.which(name)
    for path in (r"C:\Program Files\LibreOffice\program\soffice.exe",
                 r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
        if os.path.exists(path):
            return path
    return None


def to_pdf(soffice, docx_path: Path, out_dir: Path) -> Path:
    subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(out_dir), str(docx_path)],
                   check=True, capture_output=True)
    return out_dir / (docx_path.stem + ".pdf")


def page_numbers(pdf_path: Path, toc) -> dict:
    from pypdf import PdfReader
    pages = [[ln.strip() for ln in (pg.extract_text() or "").splitlines()] for pg in PdfReader(pdf_path).pages]
    found, start = {}, {"h": 0, "fig": 0, "tab": 0}
    for kind, key, _, _, marker in toc:
        group = "h" if kind in ("h1", "h2") else kind
        for i in range(start[group], len(pages)):
            hit = any(ln == marker for ln in pages[i]) if group == "h" else \
                any(ln.startswith(marker) for ln in pages[i])
            if hit:
                found[key] = i + 1
                start[group] = i
                break
    return found


def main():
    tests = run_tests()
    soffice = find_soffice()
    pages = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for attempt in range(4):
            r = build(pages, tests)
            r.doc.save(OUT_DOCX)
            if not soffice:
                print("LibreOffice not found: wrote the .docx only (page numbers in the index show '-').")
                return
            pdf = to_pdf(soffice, OUT_DOCX, tmp)
            new = page_numbers(pdf, r.toc)
            missing = [k for _, k, *_ in r.toc if k not in new]
            if missing:
                raise SystemExit(f"Could not find these in the PDF: {missing}")
            if new == pages:
                break
            pages = new
        shutil.copy(pdf, OUT_PDF)
    from pypdf import PdfReader
    print(f"Wrote {OUT_DOCX.name} and {OUT_PDF.name} ({len(PdfReader(OUT_PDF).pages)} pages, "
          f"{len(FIGURES)} figures, {len(TABLES)} tables, index stable after {attempt + 1} builds)")


if __name__ == "__main__":
    main()
