"""Design system for the Streamlit app: fonts, colours, hero headers, KPI cards, agent cards and the chart theme.
Every page uses these helpers so the whole app looks like one product."""
import html

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---- brand colours ----
NAVY = "#0B1220"         # sidebar + hero background
NAVY_2 = "#141E33"       # raised surfaces on navy
INK = "#0E1525"          # main text
MUTED = "#5B6475"        # secondary text
LINE = "#E3E6EC"         # borders / grid
BG = "#F3F4F7"           # page background
SURFACE = "#FFFFFF"      # cards / charts
AMBER = "#F5A524"        # brand highlight (eyebrows, active marks) - never used as a data colour
# ---- chart colours (validated colour-blind-safe palette, light mode) ----
BLUE = "#257de0"         # series 1 + UI accent
ORANGE = "#f47230"       # series 2 (forecast, last year)
AQUA = "#00b894"         # series 3
GOOD = "#0aac23"         # status: good (always with an arrow/label)
CRITICAL = "#dc3c3d"     # status: critical / loss
SERIES = [BLUE, ORANGE, AQUA]

FONTS = ("https://fonts.googleapis.com/css2?family=Manrope:wght@500;600;700;800&family=IBM+Plex+Sans:wght@400;500;600"
         "&family=IBM+Plex+Mono:wght@400;500&display=swap")
ICONS = "https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@24,500,0,0"

CSS = f"""
<style>
@import url('{FONTS}');
@import url('{ICONS}');

html, body, .stApp, .stMarkdown, button, input, textarea, select {{
    font-family: 'IBM Plex Sans', system-ui, sans-serif;
}}
h1, h2, h3, .display {{ font-family: 'Manrope', 'IBM Plex Sans', sans-serif !important; }}
.stApp {{ background: {BG}; color: {INK}; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1320px; }}
.stAppDeployButton, #MainMenu, [data-testid="stToolbar"] {{ display: none; }}
header[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] {{ background: {BG}; }}
code, pre, .mono {{ font-family: 'IBM Plex Mono', ui-monospace, monospace !important; }}
.ms {{ font-family: 'Material Symbols Rounded'; font-weight: normal; font-style: normal; line-height: 1;
       letter-spacing: normal; text-transform: none; display: inline-block; white-space: nowrap;
       font-feature-settings: 'liga'; -webkit-font-smoothing: antialiased; }}
@keyframes rise {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
@keyframes pulse {{ 0%,100% {{ box-shadow: 0 0 0 0 rgba(10,172,35,.45); }} 50% {{ box-shadow: 0 0 0 5px rgba(10,172,35,0); }} }}

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] {{ background: {NAVY}; border-right: 1px solid #1C2740; }}
section[data-testid="stSidebar"] * {{ color: #C9D1E0; }}
[data-testid="stNavSectionHeader"], [data-testid="stNavSectionHeader"] * {{
    color: #6F7C96 !important; font-size: 0.68rem !important; letter-spacing: 0.12em; text-transform: uppercase;
    font-weight: 600 !important; }}
[data-testid="stSidebarNavLink"] {{ border-radius: 8px; margin: 1px 0; transition: background .15s; }}
[data-testid="stSidebarNavLink"]:hover {{ background: {NAVY_2}; }}
[data-testid="stSidebarNavLink"] span {{ color: #AEB8CC !important; font-weight: 500; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{
    background: linear-gradient(90deg, rgba(37,125,224,.30), rgba(37,125,224,.06)); box-shadow: inset 3px 0 0 {AMBER}; }}
[data-testid="stSidebarNavLink"][aria-current="page"] span {{ color: #FFFFFF !important; }}
[data-testid="stSidebarLogo"] {{ height: 40px !important; max-width: 240px; }}
[data-testid="stSidebarHeader"] {{ padding-top: 1.4rem; padding-bottom: 1rem; }}
[data-testid="stSidebarNavSeparator"] {{ border-color: #1C2740; }}
section[data-testid="stSidebar"] .stButton > button {{ background: {NAVY_2}; border: 1px solid #26324D; }}
.brand {{ display: flex; gap: 12px; align-items: center; padding: 2px 2px 14px; }}
.brand .mark {{ width: 40px; height: 40px; border-radius: 11px; display: grid; place-items: center; flex: 0 0 40px;
    background: linear-gradient(135deg, {BLUE}, #1450a8); box-shadow: 0 6px 18px rgba(37,125,224,.35); }}
.brand .mark .ms {{ color: #fff !important; font-size: 22px; }}
.brand .name {{ font-family: 'Manrope', sans-serif; font-weight: 800; font-size: 1.02rem; color: #fff !important;
    letter-spacing: -0.01em; line-height: 1.15; }}
.brand .sub {{ font-size: 0.72rem; color: #7D89A3 !important; }}
.status {{ background: {NAVY_2}; border: 1px solid #22304B; border-radius: 12px; padding: 12px 14px; margin-top: 8px; }}
.status .t {{ font-size: 0.68rem; letter-spacing: .12em; text-transform: uppercase; color: #6F7C96 !important;
    font-weight: 600; margin-bottom: 8px; }}
.status .r {{ display: flex; justify-content: space-between; align-items: center; font-size: 0.8rem; padding: 3px 0; gap: 8px; }}
.status .r b {{ color: #E8ECF4 !important; font-weight: 500; font-size: 0.78rem; text-align: right; }}
.dot {{ width: 7px; height: 7px; border-radius: 50%; background: {GOOD}; display: inline-block; margin-right: 7px;
    animation: pulse 2.4s infinite; }}

/* ---------- hero header ---------- */
.hero {{ position: relative; overflow: hidden; border-radius: 18px; padding: 30px 34px; margin-bottom: 18px;
    background:
      radial-gradient(900px 300px at 85% -40%, rgba(37,125,224,.55), transparent 60%),
      radial-gradient(500px 220px at 0% 120%, rgba(245,165,36,.16), transparent 60%),
      linear-gradient(rgba(255,255,255,.035) 1px, transparent 1px) 0 0 / 28px 28px,
      linear-gradient(90deg, rgba(255,255,255,.035) 1px, transparent 1px) 0 0 / 28px 28px,
      {NAVY};
    color: #fff; animation: rise .45s ease-out; }}
.hero.small {{ padding: 22px 28px; }}
.hero .eyebrow {{ display: inline-flex; gap: 6px; align-items: center; font-size: 0.7rem; font-weight: 600;
    letter-spacing: .12em; text-transform: uppercase; color: {AMBER}; background: rgba(245,165,36,.12);
    border: 1px solid rgba(245,165,36,.3); padding: 4px 10px; border-radius: 999px; }}
.hero .eyebrow .ms {{ font-size: 15px; }}
.hero h1 {{ color: #fff; font-size: 2.2rem; font-weight: 800; letter-spacing: -0.03em; margin: 12px 0 6px;
    padding: 0; line-height: 1.1; }}
.hero.small h1 {{ font-size: 1.65rem; margin-top: 10px; }}
.hero p {{ color: #B4BED2; margin: 0; font-size: 0.98rem; max-width: 720px; line-height: 1.55; }}
.hero .facts {{ display: flex; gap: 10px; flex-wrap: wrap; margin-top: 18px; max-width: 900px; }}
.hero .fact {{ background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.1); border-radius: 10px;
    padding: 8px 12px; font-size: 0.8rem; color: #C9D1E0; display: flex; gap: 8px; align-items: center; }}
.hero .fact .ms {{ font-size: 17px; color: #7FB3F0; }}
.hero .fact b {{ color: #fff; font-weight: 600; }}
.hero .side {{ position: absolute; right: 34px; top: 32px; text-align: right; }}
.hero .side .big {{ font-family: 'Manrope', sans-serif; font-size: 2.7rem; font-weight: 800; letter-spacing: -0.03em;
    color: #fff; line-height: 1; font-variant-numeric: tabular-nums; }}
.hero .side .lbl {{ font-size: 0.75rem; color: #8F9BB3; margin-top: 6px; }}
.hero .side .chg {{ display: inline-block; margin-top: 10px; font-size: 0.78rem; font-weight: 600; color: #7BE08A;
    background: rgba(10,172,35,.16); padding: 3px 9px; border-radius: 999px; }}
.hero.has-side {{ padding-right: 250px; }}
@media (max-width: 1000px) {{ .hero .side {{ display: none; }} .hero.has-side {{ padding-right: 34px; }} }}

/* ---------- KPI cards ---------- */
.kpi-row {{ display: grid; grid-template-columns: repeat(var(--n, 5), minmax(0, 1fr)); gap: 14px; margin-bottom: 18px; }}
.kpi {{ position: relative; background: {SURFACE}; border: 1px solid {LINE}; border-radius: 14px; padding: 16px 18px 14px;
    box-shadow: 0 1px 2px rgba(14,21,37,.04); transition: transform .15s, box-shadow .15s; animation: rise .5s ease-out both; }}
.kpi:hover {{ transform: translateY(-2px); box-shadow: 0 10px 24px rgba(14,21,37,.08); }}
.kpi .top {{ display: flex; align-items: center; gap: 10px; }}
.kpi .ic {{ width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center; background: #EAF2FD; flex: 0 0 34px; }}
.kpi .ic .ms {{ font-size: 19px; color: {BLUE}; }}
.kpi .ic.red {{ background: #FCECEC; }} .kpi .ic.red .ms {{ color: {CRITICAL}; }}
.kpi .ic.amber {{ background: #FEF4E2; }} .kpi .ic.amber .ms {{ color: #C27C0E; }}
.kpi .ic.green {{ background: #E6F6E9; }} .kpi .ic.green .ms {{ color: #13741f; }}
.kpi .label {{ font-size: 0.8rem; color: {MUTED}; font-weight: 500; line-height: 1.2; }}
.kpi .value {{ font-family: 'Manrope', sans-serif; font-size: clamp(1.1rem, 1.55vw, 1.6rem); white-space: nowrap; font-weight: 800; letter-spacing: -0.02em;
    margin-top: 12px; font-variant-numeric: tabular-nums; color: {INK}; }}
.kpi .delta {{ font-size: 0.75rem; color: {MUTED}; margin-top: 6px; font-variant-numeric: tabular-nums;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.pill {{ display: inline-block; font-weight: 600; padding: 2px 7px; border-radius: 999px; margin-right: 5px; }}
.pill.up {{ color: #13741f; background: #E6F6E9; }} .pill.down {{ color: #b42e2f; background: #FCECEC; }}
.kpi svg.spark {{ display: block; width: 100%; height: 28px; margin-top: 10px; }}

/* ---------- cards, sections ---------- */
[class*="st-key-card"] {{ background: {SURFACE}; border-color: {LINE} !important;
    border-radius: 14px !important; box-shadow: 0 1px 3px rgba(14,21,37,.05); }}
[data-testid="stTextAreaRootElement"], [data-testid="stTextInputRootElement"] {{ background: #F7F8FA; }}
.section {{ display: flex; align-items: center; gap: 8px; font-family: 'Manrope', sans-serif; font-size: 1rem;
    font-weight: 700; margin: 0.1rem 0 0.4rem; color: {INK}; }}
.section .ms {{ font-size: 19px; color: {BLUE}; }}
.section .note {{ font-family: 'IBM Plex Sans', sans-serif; font-weight: 400; }}
.note {{ font-size: 0.8rem; color: {MUTED}; }}
.h2 {{ font-family: 'Manrope', sans-serif; font-size: 1.25rem; font-weight: 800; letter-spacing: -0.02em; margin: 18px 0 2px; color: {INK}; }}
.h2-sub {{ font-size: 0.86rem; color: {MUTED}; margin-bottom: 12px; }}

/* ---------- agent cards ---------- */
.agents {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-bottom: 8px; }}
a.agent-card {{ text-decoration: none !important; color: {INK} !important; background: {SURFACE}; border: 1px solid {LINE};
    border-radius: 14px; padding: 18px; display: block; transition: all .18s; animation: rise .5s ease-out both; }}
a.agent-card:hover {{ border-color: {BLUE}; transform: translateY(-3px); box-shadow: 0 14px 30px rgba(37,125,224,.12); }}
.agent-card .row {{ display: flex; justify-content: space-between; align-items: center; }}
.agent-card .ic {{ width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center;
    background: linear-gradient(135deg, {NAVY}, #22304B); }}
.agent-card .ic .ms {{ color: #fff; font-size: 21px; }}
.agent-card .role {{ font-size: 0.66rem; letter-spacing: .1em; text-transform: uppercase; color: {MUTED}; font-weight: 600;
    border: 1px solid {LINE}; padding: 3px 8px; border-radius: 999px; }}
.agent-card .nm {{ font-family: 'Manrope', sans-serif; font-weight: 800; font-size: 1.05rem; margin-top: 14px; color: {INK}; }}
.agent-card .ds {{ font-size: 0.85rem; color: {MUTED}; margin-top: 4px; line-height: 1.45; min-height: 2.6em; }}
.agent-card .go {{ font-size: 0.8rem; font-weight: 600; color: {BLUE}; margin-top: 12px; display: flex; align-items: center; gap: 4px; }}
.agent-card .go .ms {{ font-size: 16px; transition: transform .18s; }}
a.agent-card:hover .go .ms {{ transform: translateX(3px); }}

/* ---------- pipeline (copilot) ---------- */
.pipe {{ display: flex; align-items: center; margin: 0 0 16px; background: {SURFACE}; border: 1px solid {LINE};
    border-radius: 14px; padding: 14px 20px; }}
.pipe .st {{ display: flex; align-items: center; gap: 10px; flex: 0 0 auto; }}
.pipe .st .b {{ width: 36px; height: 36px; border-radius: 50%; display: grid; place-items: center; border: 1.5px solid {LINE};
    background: {BG}; transition: all .3s; }}
.pipe .st .b .ms {{ font-size: 18px; color: #8A93A5; }}
.pipe .st .tx {{ font-size: 0.84rem; font-weight: 700; color: #8A93A5; font-family: 'Manrope', sans-serif; }}
.pipe .st .tx small {{ display: block; font-weight: 400; font-size: 0.72rem; font-family: 'IBM Plex Sans', sans-serif; }}
.pipe .st.done .b {{ background: {BLUE}; border-color: {BLUE}; }} .pipe .st.done .b .ms {{ color: #fff; }}
.pipe .st.done .tx {{ color: {INK}; }}
.pipe .st.now .b {{ background: {NAVY}; border-color: {AMBER}; box-shadow: 0 0 0 5px rgba(245,165,36,.18); }}
.pipe .st.now .b .ms {{ color: {AMBER}; }} .pipe .st.now .tx {{ color: {INK}; }}
.pipe .ln {{ flex: 1 1 auto; height: 2px; background: {LINE}; margin: 0 14px; border-radius: 2px; min-width: 20px; }}
.pipe .ln.done {{ background: {BLUE}; }}

/* ---------- plan steps ---------- */
.step {{ display: flex; gap: 14px; padding: 12px 0; border-bottom: 1px dashed {LINE}; align-items: flex-start; }}
.step:last-child {{ border-bottom: none; }}
.step .n {{ flex: 0 0 30px; height: 30px; border-radius: 9px; background: {NAVY}; color: #fff; font-size: 0.8rem;
    font-weight: 700; display: grid; place-items: center; font-family: 'Manrope', sans-serif; }}
.step .agent {{ font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.08em; color: {BLUE}; font-weight: 700; }}
.step .what {{ font-size: 0.93rem; margin-top: 2px; }}

/* ---------- safety rules ---------- */
.rules {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 14px; margin-bottom: 18px; }}
.rule {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 14px; padding: 16px 18px; display: flex; gap: 12px;
    animation: rise .5s ease-out both; }}
.rule .ic {{ flex: 0 0 36px; height: 36px; border-radius: 10px; background: #E6F6E9; display: grid; place-items: center; }}
.rule .ic .ms {{ color: #13741f; font-size: 19px; }}
.rule .nm {{ font-weight: 700; font-size: 0.93rem; font-family: 'Manrope', sans-serif; }}
.rule .ds {{ font-size: 0.82rem; color: {MUTED}; margin-top: 2px; line-height: 1.45; }}

/* ---------- tags ---------- */
.tag {{ display: inline-flex; align-items: center; gap: 5px; font-size: 0.74rem; font-weight: 600; padding: 3px 10px;
    border-radius: 999px; border: 1px solid {LINE}; color: {MUTED}; background: {SURFACE}; margin: 2px 4px 2px 0; }}
.tag .ms {{ font-size: 15px; }}
.tag.ok {{ border-color: #BFE6C6; color: #13741f; background: #EEF9F0; }}
.tag.warn {{ border-color: #F3C3C3; color: #b42e2f; background: #FDF1F1; }}
.tag.info {{ border-color: #C9DDF6; color: #1a5fb0; background: #EFF5FD; }}

/* ---------- widgets ---------- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{ border-radius: 10px; font-weight: 600;
    transition: all .15s; }}
button[kind="primary"], button[kind="primaryFormSubmit"] {{ background: linear-gradient(135deg, {BLUE}, #1a63c0);
    border: none; box-shadow: 0 4px 14px rgba(37,125,224,.3); }}
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover {{ transform: translateY(-1px);
    box-shadow: 0 8px 20px rgba(37,125,224,.38); border: none; }}
button[kind="primary"] *, button[kind="primaryFormSubmit"] * {{ color: #fff !important; }}
.stTextArea textarea, .stTextInput input {{ border-radius: 10px; }}
[data-testid="stChatInput"] {{ border-radius: 14px; box-shadow: 0 6px 24px rgba(14,21,37,.08); }}
div[data-testid="stExpander"] details {{ border-color: {LINE}; border-radius: 12px; background: {SURFACE}; }}
[data-testid="stChatMessage"] {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 14px; padding: 14px 16px; }}
.foot {{ margin-top: 34px; padding-top: 14px; border-top: 1px solid {LINE}; font-size: 0.75rem; color: #8A93A5;
    display: flex; justify-content: space-between; }}
</style>
"""


def icon(name: str) -> str:
    return f'<span class="ms">{html.escape(name)}</span>'


_n = [0]


def card():
    """White bordered card. Each one gets a key so the CSS can give it a white background."""
    _n[0] += 1
    return st.container(border=True, key=f"card{_n[0]}")


def setup():
    _n[0] = 0
    st.markdown(CSS, unsafe_allow_html=True)
    _register_chart_theme()


def chart(fig, key=None, where=None):
    """Plotly chart with OUR theme (theme=None stops Streamlit overriding it) and no toolbar clutter."""
    if fig.layout.height is None:
        fig.update_layout(height=320)
    if any(t.type == "bar" for t in fig.data):
        fig.update_layout(bargap=0.45)
    fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    (where or st).plotly_chart(fig, theme=None, key=key, width="stretch",
                               config={"displayModeBar": False, "displaylogo": False})


def hero(eyebrow: str, title: str, text: str = "", ico: str = "insights", facts=None, side=None, small=True):
    """Dark page header. facts: list of (icon, label, value). side: (big_value, label, change_text)."""
    f = ""
    if facts:
        f = '<div class="facts">' + "".join(
            f'<div class="fact">{icon(i)}{html.escape(l)} <b>{html.escape(v)}</b></div>' for i, l, v in facts) + "</div>"
    s = ""
    if side:
        big, lbl, chg = side
        s = (f'<div class="side"><div class="big">{html.escape(big)}</div><div class="lbl">{html.escape(lbl)}</div>'
             + (f'<div class="chg">{html.escape(chg)}</div>' if chg else "") + "</div>")
    st.markdown(f'<div class="hero {"small" if small else ""} {"has-side" if side else ""}"><span class="eyebrow">{icon(ico)}{html.escape(eyebrow)}</span>'
                f'<h1>{html.escape(title)}</h1><p>{html.escape(text)}</p>{f}{s}</div>', unsafe_allow_html=True)


def header(eyebrow: str, title: str, text: str = "", ico: str = "insights", facts=None):
    hero(eyebrow, title, text, ico, facts=facts)


def section(title: str, note: str = "", ico: str = ""):
    n = f' <span class="note">{html.escape(note)}</span>' if note else ""
    i = icon(ico) if ico else ""
    st.markdown(f'<div class="section">{i}{html.escape(title)}{n}</div>', unsafe_allow_html=True)


def heading(title: str, sub: str = ""):
    st.markdown(f'<div class="h2">{html.escape(title)}</div>' + (f'<div class="h2-sub">{html.escape(sub)}</div>' if sub else ""),
                unsafe_allow_html=True)


def spark(values, color=BLUE, w=200, h=28):
    """Tiny inline SVG trend line for KPI cards."""
    v = [float(x) for x in values if x is not None]
    if len(v) < 2:
        return ""
    lo, hi = min(v), max(v)
    rng = (hi - lo) or 1
    pts = " ".join(f"{i * w / (len(v) - 1):.1f},{h - 3 - (x - lo) / rng * (h - 6):.1f}" for i, x in enumerate(v))
    area = f"0,{h} {pts} {w},{h}"
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none">'
            f'<polygon points="{area}" fill="{color}" fill-opacity="0.08"/>'
            f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>')


def kpi_cards(items):
    """items: tuples (label, value_text, delta_pct or None, delta_note[, icon[, tone[, spark_values]]])."""
    cells = []
    for n, it in enumerate(items):
        label, value, delta, note = it[:4]
        ico = it[4] if len(it) > 4 else "monitoring"
        tone = it[5] if len(it) > 5 else ""
        sp = spark(it[6]) if len(it) > 6 and it[6] is not None else ""
        d = ""
        if delta is not None:
            cls, arrow = ("up", "&#9650;") if delta >= 0 else ("down", "&#9660;")
            d = f'<div class="delta"><span class="pill {cls}">{arrow} {abs(delta):.1f}%</span>{html.escape(note)}</div>'
        elif note:
            d = f'<div class="delta">{html.escape(note)}</div>'
        cells.append(f'<div class="kpi" style="animation-delay:{n * 60}ms"><div class="top">'
                     f'<div class="ic {tone}">{icon(ico)}</div><div class="label">{html.escape(label)}</div></div>'
                     f'<div class="value">{html.escape(value)}</div>{d}{sp}</div>')
    st.markdown(f'<div class="kpi-row" style="--n:{len(items)}">{"".join(cells)}</div>', unsafe_allow_html=True)


def agent_cards(cards):
    """cards: list of (icon, name, role, description, url_path)."""
    cells = "".join(
        f'<a class="agent-card" href="./{u}" target="_self" style="animation-delay:{i * 50}ms"><div class="row">'
        f'<div class="ic">{icon(ic)}</div><span class="role">{html.escape(r)}</span></div>'
        f'<div class="nm">{html.escape(n)}</div><div class="ds">{html.escape(d)}</div>'
        f'<div class="go">Open {icon("arrow_forward")}</div></a>'
        for i, (ic, n, r, d, u) in enumerate(cards))
    st.markdown(f'<div class="agents">{cells}</div>', unsafe_allow_html=True)


def pipeline(stage: int):
    """Copilot progress: 0 waiting for a request, 1 plan waiting for approval, 2 answered."""
    steps = [("edit_note", "Ask", "your request"), ("account_tree", "Plan", "planner agent"),
             ("how_to_reg", "Approve", "you decide"), ("hub", "Run", "specialist agents"),
             ("task_alt", "Answer", "summary + details")]
    now = {0: 0, 1: 2, 2: 5}[stage]
    out = []
    for i, (ic, t, s) in enumerate(steps):
        cls = "done" if i < now else "now" if i == now else ""
        if i:
            out.append(f'<div class="ln {"done" if i <= now else ""}"></div>')
        out.append(f'<div class="st {cls}"><div class="b">{icon(ic)}</div><div class="tx">{t}<small>{s}</small></div></div>')
    st.markdown(f'<div class="pipe">{"".join(out)}</div>', unsafe_allow_html=True)


def plan_steps(steps_text):
    """steps_text: list of (agent_name, description)."""
    rows = "".join(f'<div class="step"><div class="n">{i}</div><div><div class="agent">{html.escape(a)}</div>'
                   f'<div class="what">{html.escape(d)}</div></div></div>'
                   for i, (a, d) in enumerate(steps_text, 1))
    st.markdown(rows, unsafe_allow_html=True)


def rules(items):
    """items: list of (icon, name, description)."""
    cells = "".join(f'<div class="rule" style="animation-delay:{k * 40}ms"><div class="ic">{icon(i)}</div><div>'
                    f'<div class="nm">{html.escape(n)}</div><div class="ds">{html.escape(d)}</div></div></div>'
                    for k, (i, n, d) in enumerate(items))
    st.markdown(f'<div class="rules">{cells}</div>', unsafe_allow_html=True)


def tag(text: str, kind: str = "", ico: str = ""):
    return f'<span class="tag {kind}">{icon(ico) if ico else ""}{html.escape(text)}</span>'


def footer():
    st.markdown('<div class="foot"><span>Retail Sales BI Copilot · AI-602 Agentic AI-Driven BI</span>'
                '<span>SASCMA English Medium College, Surat · 2026-27</span></div>', unsafe_allow_html=True)


def md(text: str):
    """Show LLM text: escape $ so Streamlit does not read it as LaTeX, keep line breaks."""
    st.markdown(str(text).replace("$", "\\$"))


def money(v, decimals=0):
    sign = "-" if v < 0 else ""
    return f"{sign}${abs(v):,.{decimals}f}"


def short_money(v):
    sign = "-" if v < 0 else ""
    v = abs(v)
    if v >= 1e6:
        return f"{sign}${v / 1e6:.2f}M"
    if v >= 1e3:
        return f"{sign}${v / 1e3:.0f}K"
    return f"{sign}${v:,.0f}"


def _register_chart_theme():
    if "copilot" in pio.templates:
        pio.templates.default = "copilot"
        return
    t = go.layout.Template()
    t.layout = go.Layout(
        font=dict(family="IBM Plex Sans, system-ui, sans-serif", size=12, color=INK),
        colorway=SERIES, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=8, r=16, t=52, b=8), height=320,
        title=dict(font=dict(family="Manrope, IBM Plex Sans, sans-serif", size=15, color=INK, weight=700),
                   x=0.01, xanchor="left", y=0.96),
        xaxis=dict(showgrid=False, linecolor=LINE, tickcolor=LINE, ticks="outside", tickfont=dict(color=MUTED),
                   title=dict(font=dict(color=MUTED, size=11))),
        yaxis=dict(gridcolor="#EDEFF3", zeroline=True, zerolinecolor="#BDC3CE", linecolor=LINE,
                   tickfont=dict(color=MUTED), title=dict(font=dict(color=MUTED, size=11))),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1, font=dict(size=11, color=MUTED),
                    bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor=NAVY, bordercolor=NAVY, font=dict(color="#fff", size=12)),
        hovermode="x unified", bargap=0.35,
    )
    t.data.bar = [go.Bar(marker=dict(cornerradius=4, line=dict(width=0)))]
    t.data.scatter = [go.Scatter(line=dict(width=2.2), marker=dict(size=8))]
    pio.templates["copilot"] = t
    pio.templates.default = "copilot"
