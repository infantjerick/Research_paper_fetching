import os
import time

import streamlit as st
import base64

from paper_fetching import (
    build_faiss_index,
    download_pdf,
    generate_explanation,
    load_model,
    retrieve_top_papers,
    search_arxiv,
)
import streamlit.components.v1 as components

def decrypted_text(text):
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
    body {{
        margin:0;
        background:transparent;
        overflow:hidden;
        font-family:Inter,sans-serif;
    }}

    #decrypt {{
        color:white;
        font-size:30px;
        font-weight:700;
        letter-spacing:1px;
        cursor:pointer;
        user-select:none;
    }}
    </style>
    </head>

    <body>

    <div id="decrypt">{text}</div>

    <script>

    const chars =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%^&*()";

    const el = document.getElementById("decrypt");
    const original = "{text}";

    let interval;

    function randomChar(){{
        return chars[Math.floor(Math.random()*chars.length)];
    }}

    function decrypt(){{
        let iteration = 0;

        clearInterval(interval);

        interval = setInterval(()=>{{

            el.innerText = original
            .split("")
            .map((letter,index)=>{{
                if(index<iteration)
                    return original[index];

                if(letter===" ")
                    return " ";

                return randomChar();
            }})
            .join("");

            iteration += 1/3;

            if(iteration>=original.length){{
                clearInterval(interval);
                el.innerText=original;
            }}

        }},30);
    }}

    decrypt();

    el.addEventListener("mouseenter",decrypt);

    </script>

    </body>
    </html>
    """

    components.html(html,height=30)

# ─────────────────────────────────────────────────────────────────────────────
#  PAGE CONFIG
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="PaFet",
    page_icon="⬡",
    layout="wide",
    initial_sidebar_state="expanded",   # sidebar open by default; toggle works natively
)

# ─────────────────────────────────────────────────────────────────────────────
#  COLOUR CONSTANTS  (hardcoded hex — CSS vars don't resolve in inline styles)
# ─────────────────────────────────────────────────────────────────────────────
BG        = "#0d1117"
SURFACE   = "#161b27"
SURFACE2  = "#1e2433"
BORDER    = "rgba(255,255,255,0.07)"
INK       = "#eef2ff"
MUTED     = "#8892a4"
FAINT     = "#3d4a5c"
INDIGO    = "#6366f1"
INDIGO_LO = "rgba(99,102,241,0.14)"
AMBER     = "#f59e0b"
AMBER_LO  = "rgba(245,158,11,0.13)"
GREEN     = "#10b981"

# ─────────────────────────────────────────────────────────────────────────────
#  GLOBAL CSS
#  FIX 1: removed  `header { visibility: hidden }`  — that selector also hides
#          the sidebar collapse arrow.  We only hide the Streamlit footer now.
#  FIX 2: all CSS variables are also expressed as hardcoded hex for selectors
#          that Streamlit re-renders inside iframes (metrics, expanders, etc.)
# ─────────────────────────────────────────────────────────────────────────────
CUSTOM_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Inter:wght@400;500;600&display=swap');

/* TOKENS */
:root {{
    --bg:        {BG};
    --surface:   {SURFACE};
    --surface2:  {SURFACE2};
    --border:    {BORDER};
    --ink:       {INK};
    --muted:     {MUTED};
    --indigo:    {INDIGO};
    --indigo-lo: {INDIGO_LO};
    --amber:     {AMBER};
    --amber-lo:  {AMBER_LO};
    --green:     {GREEN};
}}

/* GLOBAL */
html, body, [class*="css"] {{
    font-family: 'Inter', sans-serif !important;
    color: {INK} !important;
}}

.stApp {{
    background: {BG} !important;
}}

.block-container {{
    padding-top: 1.75rem !important;
    padding-bottom: 3rem !important;
    max-width: 1280px !important;
}}

/* SIDEBAR  — only colour, no layout override so toggle stays intact */
section[data-testid="stSidebar"] {{
    background: {SURFACE} !important;
    border-right: 1px solid {BORDER} !important;
}}

section[data-testid="stSidebar"] * {{
    color: {INK} !important;
}}

/* sidebar collapse button — make it visible on dark bg */
button[data-testid="baseButton-headerNoPadding"],
button[kind="header"] {{
    color: {MUTED} !important;
    background: transparent !important;
}}

/* INPUTS */
div[data-testid="stTextInput"] input {{
    background: {SURFACE2} !important;
    border: 1px solid {BORDER} !important;
    border-radius: 10px !important;
    color: {INK} !important;
    font-family: 'Inter', sans-serif !important;
}}
div[data-testid="stTextInput"] input:focus {{
    border-color: {INDIGO} !important;
    box-shadow: 0 0 0 3px {INDIGO_LO} !important;
}}
div[data-testid="stTextInput"] label,
div[data-testid="stSlider"] label,
div[data-testid="stSelectbox"] label {{
    color: {MUTED} !important;
    font-size: 0.82rem !important;
}}

/* SELECTBOX */
div[data-testid="stSelectbox"] > div > div {{
    background: {SURFACE2} !important;
    border: 1px solid {BORDER} !important;
    border-radius: 10px !important;
    color: {INK} !important;
}}

/* SLIDER track */
div[data-testid="stSlider"] div[data-testid="stTickBarMin"],
div[data-testid="stSlider"] div[data-testid="stTickBarMax"] {{
    color: {MUTED} !important;
}}

/* BUTTONS — primary */
.stButton > button[kind="primary"],
button[kind="primary"] {{
    background: {INDIGO} !important;
    border: none !important;
    color: #fff !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 600 !important;
    font-size: 0.9rem !important;
    border-radius: 10px !important;
    transition: all 0.2s ease !important;
}}
.stButton > button[kind="primary"]:hover {{
    background: #818cf8 !important;
    box-shadow: 0 0 20px rgba(99,102,241,0.4) !important;
    transform: translateY(-1px) !important;
}}

/* BUTTONS — secondary */
.stButton > button:not([kind="primary"]) {{
    background: {SURFACE2} !important;
    border: 1px solid {BORDER} !important;
    color: {INK} !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    border-radius: 10px !important;
    transition: all 0.2s ease !important;
}}
.stButton > button:not([kind="primary"]):hover {{
    border-color: {INDIGO} !important;
    color: #818cf8 !important;
}}

/* DOWNLOAD BUTTON */
div[data-testid="stDownloadButton"] > button {{
    background: {SURFACE2} !important;
    border: 1px solid {BORDER} !important;
    color: {INK} !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 600 !important;
    border-radius: 10px !important;
    transition: all 0.2s ease !important;
    width: 100% !important;
}}
div[data-testid="stDownloadButton"] > button:hover {{
    border-color: {INDIGO} !important;
    color: #818cf8 !important;
}}

/* LINK BUTTON */
a[data-testid="stLinkButton"] {{
    background: {SURFACE2} !important;
    border: 1px solid {BORDER} !important;
    color: {MUTED} !important;
    border-radius: 10px !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-size: 0.88rem !important;
    font-weight: 600 !important;
    transition: all 0.2s ease !important;
}}
a[data-testid="stLinkButton"]:hover {{
    border-color: {INDIGO} !important;
    color: #818cf8 !important;
}}

/* METRICS */
div[data-testid="stMetric"] {{
    background: {SURFACE} !important;
    border: 1px solid {BORDER} !important;
    border-radius: 14px !important;
    padding: 1rem 1.25rem !important;
}}
div[data-testid="stMetricValue"] {{
    font-family: 'Space Grotesk', sans-serif !important;
    font-size: 1.7rem !important;
    font-weight: 700 !important;
    color: {INK} !important;
}}
div[data-testid="stMetricLabel"] {{
    font-size: 0.75rem !important;
    text-transform: uppercase !important;
    letter-spacing: 0.07em !important;
    color: {MUTED} !important;
    font-weight: 600 !important;
}}

/* TABS */
.stTabs [data-baseweb="tab-list"] {{
    background: {SURFACE} !important;
    border-radius: 14px !important;
    padding: 0.3rem !important;
    border: 1px solid {BORDER} !important;
    gap: 0.25rem !important;
}}
.stTabs [data-baseweb="tab"] {{
    background: transparent !important;
    border-radius: 10px !important;
    color: {MUTED} !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
    border: none !important;
    padding: 0.5rem 1.25rem !important;
    transition: all 0.2s ease !important;
}}
.stTabs [aria-selected="true"] {{
    background: {INDIGO} !important;
    color: #ffffff !important;
}}

/* EXPANDERS */
div[data-testid="stExpander"] {{
    background: {SURFACE} !important;
    border: 1px solid {BORDER} !important;
    border-radius: 14px !important;
    overflow: hidden !important;
}}
div[data-testid="stExpander"] summary {{
    color: {MUTED} !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-size: 0.88rem !important;
    font-weight: 600 !important;
    background: {SURFACE} !important;
    padding: 0.75rem 1rem !important;
}}
div[data-testid="stExpander"] summary:hover {{
    color: {INK} !important;
}}

/* ALERTS */
div[data-testid="stAlert"] {{
    border-radius: 10px !important;
    font-size: 0.9rem !important;
}}

/* DIVIDER */
hr {{ border-color: {BORDER} !important; }}

/* PROGRESS */
div[data-testid="stProgressBar"] > div > div {{
    background: {INDIGO} !important;
}}

/* SPINNER TEXT */
div[data-testid="stSpinner"] p {{
    color: {MUTED} !important;
    font-size: 0.88rem !important;
}}

/* CAPTION */
.stCaption, div[data-testid="stCaptionContainer"] {{
    color: {MUTED} !important;
    font-size: 0.8rem !important;
}}

/* MARKDOWN TEXT inside main area */
.stMarkdown p, .stMarkdown li {{
    color: {INK} !important;
}}

/* HIDE only the footer, NOT the header (header has the sidebar toggle) */
footer {{ visibility: hidden !important; }}

/* ── PAPER CARD  (FIX 3: uses only inline styles in Python, no class refs) ── */
/* These classes ARE used — only in st.markdown blocks that are not nested
   inside columns/tabs where the shadow DOM breaks var() resolution.          */
.arxiv-card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 18px;
    padding: 1.2rem 1.35rem;
    margin-bottom: 0.9rem;
    transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
}}
.arxiv-card:hover {{
    transform: translateY(-3px);
    border-color: rgba(99,102,241,0.45);
    box-shadow: 0 8px 32px rgba(99,102,241,0.1);
}}

/* EYEBROW LABEL */
.eyebrow {{
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: {INDIGO};
    margin-bottom: 0.4rem;
    font-family: 'Space Grotesk', sans-serif;
    display: block;
}}

/* BRAND */
.brand-wrap {{
    margin-bottom: 0.25rem;
}}
.brand-name {{
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.3rem;
    font-weight: 700;
    color: {INK};
    letter-spacing: -0.02em;
}}
.brand-hex {{
    color: {INDIGO};
    font-size: 1.35rem;
    margin-right: 0.4rem;
}}
.brand-tag {{
    font-size: 0.82rem;
    color: {MUTED};
    margin-bottom: 1.4rem;
    line-height: 1.55;
}}

/* STATUS */
.status-row {{
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.82rem;
    color: {MUTED};
    margin-bottom: 1.25rem;
    font-family: 'Inter', sans-serif;
}}
.dot-live {{
    width: 7px; height: 7px;
    border-radius: 50%;
    background: {GREEN};
    box-shadow: 0 0 7px {GREEN};
    display: inline-block;
    animation: breathe 2.5s ease-in-out infinite;
    flex-shrink: 0;
}}
.dot-off {{
    width: 7px; height: 7px;
    border-radius: 50%;
    background: {FAINT};
    display: inline-block;
    flex-shrink: 0;
}}
@keyframes breathe {{
    0%, 100% {{ opacity: 1; }}
    50%       {{ opacity: 0.35; }}
}}

/* STEP */
.step-row {{
    display: flex;
    align-items: flex-start;
    gap: 0.7rem;
    margin-bottom: 0.7rem;
}}
.step-num {{
    flex-shrink: 0;
    width: 1.45rem; height: 1.45rem;
    border-radius: 50%;
    background: {INDIGO_LO};
    color: {INDIGO};
    font-family: 'Space Grotesk', sans-serif;
    font-size: 0.7rem;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-top: 0.05rem;
}}
.step-text {{
    font-size: 0.83rem;
    color: {MUTED};
    line-height: 1.5;
}}
.step-text strong {{ color: {INK}; }}

/* EMPTY STATE */
.empty-state {{
    background: {SURFACE};
    border: 1px dashed rgba(99,102,241,0.2);
    border-radius: 18px;
    padding: 3rem 2rem;
    text-align: center;
}}
.empty-icon  {{ font-size: 1.8rem; margin-bottom: 0.6rem; opacity: 0.45; display: block; }}
.empty-title {{ font-family: 'Space Grotesk', sans-serif; font-size: 1rem; font-weight: 600; color: {MUTED}; margin-bottom: 0.3rem; display: block; }}
.empty-hint  {{ font-size: 0.84rem; color: {FAINT}; display: block; }}

/* HERO */
.hero-title {{
    font-family: 'Space Grotesk', sans-serif;
    font-size: clamp(1.65rem, 2.5vw, 2.3rem);
    font-weight: 700;
    color: {INK};
    margin: 0;
    padding: 0;
    letter-spacing: -0.03em;
    line-height: 1.2;
}}
.hero-sub {{
    font-size: 0.97rem;
    color: {MUTED};
    margin: 0;
    line-height: 1.65;
}}
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
#  SESSION STATE
# ─────────────────────────────────────────────────────────────────────────────
def init_session_state():
    defaults = {
        "papers":                [],
        "ranked_papers":         [],
        "index":                 None,
        "model":                 None,
        "query":                 "",
        "selected_paper_idx":    0,
        "explanation":           "",
        "explanation_paper_idx": None,
        "search_complete":       False,
        "last_search_time":      None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_session_state()


# ─────────────────────────────────────────────────────────────────────────────
#  CACHED MODEL LOADER
# ─────────────────────────────────────────────────────────────────────────────
@st.cache_resource(show_spinner="Loading embedding model…")
def get_model():
    return load_model()


# ─────────────────────────────────────────────────────────────────────────────
#  PAPER CARD  (FIX 3)
#  Root cause: custom CSS class names applied via st.markdown don't resolve
#  inside Streamlit columns/tabs because the component shadow DOM doesn't
#  inherit the <style> injected at the top level.
#  Fix: render each card using native st.* widgets (st.markdown with only
#  simple inline styles using hardcoded hex, st.caption, st.divider).
#  No class names used inside the card body — only the wrapper div uses
#  .arxiv-card which IS resolved because it's in the outer scope.
# ─────────────────────────────────────────────────────────────────────────────
def render_paper_card(paper, show_rank=True):
    authors = ", ".join(paper.get("authors", [])[:3])
    if len(paper.get("authors", [])) > 3:
        authors += " et al."

    # Rank pill  — gradient circle, only shown when show_rank=True
    rank_html = ""
    if show_rank and "rank" in paper:
        rank_html = (
            f'<span style="display:inline-flex;align-items:center;justify-content:center;'
            f'width:2rem;height:2rem;border-radius:50%;'
            f'background:linear-gradient(135deg,#6366f1,#a855f7);'
            f'color:#fff;font-family:Space Grotesk,sans-serif;font-weight:700;'
            f'font-size:0.75rem;box-shadow:0 0 10px rgba(99,102,241,0.4);'
            f'margin-right:0.6rem;vertical-align:middle;">#{paper["rank"]}</span>'
        )

    # Relevance badge
    badge_html = ""
    if "similarity" in paper:
        badge_html = (
            f'<span style="display:inline-flex;align-items:center;gap:0.3rem;'
            f'background:{AMBER_LO};color:{AMBER};'
            f'font-size:0.75rem;font-weight:700;font-family:Space Grotesk,sans-serif;'
            f'padding:0.2rem 0.6rem;border-radius:999px;'
            f'border:1px solid rgba(245,158,11,0.22);">'
            f'● {paper["similarity"]}% match</span>'
        )

    abstract_preview = paper["summary"][:360]
    if len(paper["summary"]) > 360:
        abstract_preview += "…"

    st.markdown(
        f"""
        <div style="background:{SURFACE};border:1px solid {BORDER};border-radius:18px;
                    padding:1.2rem 1.4rem;margin-bottom:0.85rem;
                    transition:transform 0.22s ease,border-color 0.22s ease,box-shadow 0.22s ease;">
            <div style="display:flex;align-items:flex-start;gap:0.5rem;margin-bottom:0.65rem;">
                <div style="flex:1;min-width:0;">
                    <p style="font-family:'Space Grotesk',sans-serif;font-size:0.98rem;
                               font-weight:600;color:{INK};margin:0 0 0.3rem 0;
                               line-height:1.4;">{rank_html}{paper["title"]}</p>
                    <p style="font-size:0.82rem;color:{MUTED};margin:0;
                               white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                        {authors}
                    </p>
                </div>
            </div>
            <p style="font-size:0.88rem;color:{MUTED};line-height:1.65;margin:0 0 0.75rem 0;">
                {abstract_preview}
            </p>
            <div>{badge_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
#  SEARCH RUNNER
# ─────────────────────────────────────────────────────────────────────────────
def run_search(query, top_k):
    progress = st.progress(0, text="Connecting to arXiv…")
    time.sleep(0.1)
    progress.progress(15, text="Fetching papers from arXiv API…")

    papers = search_arxiv(query)
    if not papers:
        progress.empty()
        return False, "No papers found for that query. Try broader keywords."

    progress.progress(45, text="Loading semantic search model…")
    if st.session_state.model is None:
        st.session_state.model = get_model()

    progress.progress(70, text="Building FAISS vector index…")
    index = build_faiss_index(papers, st.session_state.model)

    progress.progress(90, text="Ranking by relevance…")
    ranked = retrieve_top_papers(query, papers, index, st.session_state.model, top_k)

    progress.progress(100, text="Done.")
    time.sleep(0.15)
    progress.empty()

    st.session_state.papers                = papers
    st.session_state.ranked_papers         = ranked
    st.session_state.index                 = index
    st.session_state.query                 = query
    st.session_state.search_complete       = True
    st.session_state.last_search_time      = time.strftime("%H:%M")
    st.session_state.explanation           = ""
    st.session_state.explanation_paper_idx = None
    st.session_state.selected_paper_idx    = 0

    return True, f"Found {len(papers)} papers · showing top {len(ranked)} matches"


# ─────────────────────────────────────────────────────────────────────────────
#  SIDEBAR
#  FIX 2: no CSS touches the sidebar collapse button — Streamlit's native
#  toggle works out of the box as long as we don't override `header` visibility
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        f"""
        <div class="brand-wrap">
            <span class="brand-hex">⬡</span>
            <span class="brand-name">PaFet</span>
        </div>
        <p class="brand-tag">Semantic paper finder.</p>
        """,
        unsafe_allow_html=True,
    )

    hf_ready = bool(os.getenv("HF_TOKEN"))
    dot_cls  = "dot-live" if hf_ready else "dot-off"
    dot_txt  = "API ready" if hf_ready else "HF_TOKEN missing"
    st.markdown(
        f'<div class="status-row"><span class="{dot_cls}"></span>{dot_txt}</div>',
        unsafe_allow_html=True,
    )

    st.markdown('<span class="eyebrow">Search</span>', unsafe_allow_html=True)
    query = st.text_input(
        "Topic",
        value=st.session_state.query,
        placeholder="e.g. diffusion models",
        label_visibility="collapsed",
    )
    top_k = st.slider("Top results to show", min_value=1, max_value=50, value=5)
    search_clicked = st.button("Search Papers", type="primary", use_container_width=True)

    st.divider()

    st.markdown('<span class="eyebrow">Workflow</span>', unsafe_allow_html=True)
    for num, label, detail in [
        ("1", "Fetch",   "arXiv API · up to 50 papers"),
        ("2", "Embed",   "MiniLM title + abstract vectors"),
        ("3", "Rank",    "FAISS cosine similarity"),
        ("4", "Explain", "Qwen 2.5 via Hugging Face"),
    ]:
        st.markdown(
            f'<div class="step-row">'
            f'<div class="step-num">{num}</div>'
            f'<div class="step-text"><strong>{label}</strong> — {detail}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

   


# ─────────────────────────────────────────────────────────────────────────────
#  HEADER
# ─────────────────────────────────────────────────────────────────────────────
hdr_left, hdr_right = st.columns([3, 1], vertical_alignment="center")
with hdr_left:
    decrypted_text("PaFet")
    st.markdown(
        '<p class="hero-sub">ArXiv Papers finder</p>',
        unsafe_allow_html=True,
    )
with hdr_right:
    if st.session_state.search_complete:
        st.metric("Indexed", len(st.session_state.papers))


# ─────────────────────────────────────────────────────────────────────────────
#  SEARCH TRIGGER
# ─────────────────────────────────────────────────────────────────────────────
if search_clicked:
    if not query.strip():
        st.warning("Enter a research topic to begin.")
    else:
        ok, message = run_search(query.strip(), top_k)
        if ok:
            st.success(message)
        else:
            st.warning(message)


# ─────────────────────────────────────────────────────────────────────────────
#  TABS
# ─────────────────────────────────────────────────────────────────────────────
tab_discover, tab_results, tab_insight = st.tabs(
    ["  Discover  ", "  Ranked Results  ", "  Paper Insight  "]
)


# ══════════════════════════════════════════════════════════════════════════════
#  TAB 1 — DISCOVER
# ══════════════════════════════════════════════════════════════════════════════
with tab_discover:
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        st.metric(
            "Total Retrieved",
            len(st.session_state.papers) if st.session_state.search_complete else "—",
        )
    with col_b:
        st.metric(
            "Top Matches",
            len(st.session_state.ranked_papers) if st.session_state.search_complete else "—",
        )
    with col_c:
        st.metric("Last Search", st.session_state.last_search_time or "—")

    st.markdown("<br>", unsafe_allow_html=True)

    if not st.session_state.search_complete:
        st.markdown(
            f"""
            <div class="empty-state">
                <span class="empty-icon">⬡</span>
                <span class="empty-title">Enter a topic in the sidebar to begin</span>
                <span class="empty-hint">
                    Try: <em>diffusion models</em> &nbsp;·&nbsp;
                    <em>graph neural networks</em> &nbsp;·&nbsp;
                    <em>reinforcement learning robotics</em>
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<span class="eyebrow">Query</span>'
            f'<p style="font-family:\'Space Grotesk\',sans-serif;font-size:1.05rem;'
            f'font-weight:600;color:{INK};margin-bottom:1.25rem;">'
            f'{st.session_state.query}</p>',
            unsafe_allow_html=True,
        )

        prev_col, action_col = st.columns([1, 1], gap="large")

        with prev_col:
            st.markdown('<span class="eyebrow">Top Match</span>', unsafe_allow_html=True)
            if st.session_state.ranked_papers:
                render_paper_card(st.session_state.ranked_papers[0])

        with action_col:
            st.markdown('<span class="eyebrow">Quick Actions</span>', unsafe_allow_html=True)
            top = st.session_state.ranked_papers[0]
            st.link_button("Open on arXiv ↗", top["paper_url"], use_container_width=True)

            with st.spinner("Preparing PDF…"):
                pdf_bytes, filename = download_pdf(top["pdf_url"], top["title"])

            if pdf_bytes:
                st.download_button(
                    "⬇  Download Top Paper PDF",
                    data=pdf_bytes,
                    file_name=filename,
                    mime="application/pdf",
                    use_container_width=True,
                )
            else:
                st.caption("PDF unavailable for the top result.")


# ══════════════════════════════════════════════════════════════════════════════
#  TAB 2 — RANKED RESULTS
# ══════════════════════════════════════════════════════════════════════════════
with tab_results:
    if not st.session_state.ranked_papers:
        st.markdown(
            f"""
            <div class="empty-state">
                <span class="empty-icon">◈</span>
                <span class="empty-title">No results yet</span>
                <span class="empty-hint">Run a search from the sidebar to see semantically ranked papers.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        list_col, action_col = st.columns([2, 1], gap="large")
        

        with list_col:
            st.markdown('<span class="eyebrow">Papers ranked by relevance</span>', unsafe_allow_html=True)
            for paper in st.session_state.ranked_papers:
                render_paper_card(paper)

        with action_col:
            st.markdown('<span class="eyebrow">Select a paper</span>', unsafe_allow_html=True)

            labels = [
                f"#{p['rank']} · {p['title'][:52]}{'…' if len(p['title']) > 52 else ''}"
                for p in st.session_state.ranked_papers
            ]

            selected_idx = st.selectbox(
                "Paper",
                range(len(st.session_state.ranked_papers)),
                format_func=lambda i: labels[i],
                index=st.session_state.selected_paper_idx,
                label_visibility="collapsed",
            )
            st.session_state.selected_paper_idx = selected_idx
            selected = st.session_state.ranked_papers[selected_idx]

            st.metric("Relevance", f"{selected['similarity']}%")
            st.link_button("Open Abstract Page ↗", selected["paper_url"], use_container_width=True)

            with st.spinner("Fetching PDF…"):
                pdf_data, pdf_name = download_pdf(selected["pdf_url"], selected["title"])

            if pdf_data:
                st.download_button(
                    "⬇  Download PDF",
                    data=pdf_data,
                    file_name=pdf_name,
                    mime="application/pdf",
                    use_container_width=True,
                )

            if st.button("Analyze in Paper Insight →", use_container_width=True):
                st.session_state.selected_paper_idx    = selected_idx
                st.session_state.explanation           = ""
                st.session_state.explanation_paper_idx = None
                st.info("Switch to the **Paper Insight** tab.")


# ══════════════════════════════════════════════════════════════════════════════
#  TAB 3 — PAPER INSIGHT
# ══════════════════════════════════════════════════════════════════════════════
with tab_insight:
    if not st.session_state.ranked_papers:
        st.markdown(
            f"""
            <div class="empty-state">
                <span class="empty-icon">✦</span>
                <span class="empty-title">Nothing to analyse yet</span>
                <span class="empty-hint">Search for papers first, then select one to explain.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        left_col, right_col = st.columns([1.2, 1], gap="large")

        with left_col:
            st.markdown('<span class="eyebrow">Choose paper</span>', unsafe_allow_html=True)

            options = [
                f"#{p['rank']} · {p['title'][:62]}{'…' if len(p['title']) > 62 else ''}"
                for p in st.session_state.ranked_papers
            ]

            chosen_idx = st.selectbox(
                "Paper to explain",
                range(len(st.session_state.ranked_papers)),
                format_func=lambda i: options[i],
                index=st.session_state.selected_paper_idx,
                label_visibility="collapsed",
            )
            st.session_state.selected_paper_idx = chosen_idx
            selected_paper = st.session_state.ranked_papers[chosen_idx]

            render_paper_card(selected_paper, show_rank=False)

              # ---------------- FULL ABSTRACT ----------------
            with st.expander("📖 Full Abstract", expanded=False):
                st.write(selected_paper["summary"])


# ---------------- ORIGINAL PDF ----------------
            with st.expander("📄 View Original Paper (PDF)", expanded=False):

                pdf_bytes, filename = download_pdf(
                    selected_paper["pdf_url"],
                    selected_paper["title"]
                )

                if pdf_bytes:
        

                    base64_pdf = base64.b64encode(pdf_bytes).decode("utf-8")

                    pdf_display = f"""
                    <iframe
                        src="data:application/pdf;base64,{base64_pdf}"
                        width="100%"
                        height="10000"
                        style="border:none;border-radius:12px;">
                    </iframe>
                    """

                    pdf_bytes, filename = download_pdf(
                        selected_paper["pdf_url"],
                        selected_paper["title"]
                    )

                    if pdf_bytes:
                        st.download_button(
                            "⬇ Download PDF",
                            pdf_bytes,
                            file_name=filename,
                            mime="application/pdf",
                        )

                        st.pdf(pdf_bytes,height=1200)

                    

                else:
                    st.error("Unable to load PDF.")

        with right_col:
            st.markdown('<span class="eyebrow">AI Explanation</span>', unsafe_allow_html=True)

            if not os.getenv("HF_TOKEN"):
                st.error("Set `HF_TOKEN` in your `.env` file to enable explanations.")
            else:
                if st.button("Generate Explanation", type="primary", use_container_width=True):
                    with st.spinner("Qwen 2.5 is reading the paper…"):
                        try:
                            st.session_state.explanation           = generate_explanation(selected_paper)
                            st.session_state.explanation_paper_idx = chosen_idx
                        except Exception as exc:
                            st.error(f"Generation failed: {exc}")
                            st.session_state.explanation           = ""
                            st.session_state.explanation_paper_idx = None

                if (
                    st.session_state.explanation
                    and st.session_state.explanation_paper_idx == chosen_idx
                ):
                    # Render explanation — use st.markdown (not unsafe_allow_html)
                    # so Streamlit's own markdown renderer handles bold headings etc.
                    st.markdown(st.session_state.explanation)
                    st.markdown("<br>", unsafe_allow_html=True)
                    st.download_button(
                        "⬇  Save Explanation as .txt",
                        data=st.session_state.explanation,
                        file_name="explanation.txt",
                        mime="text/plain",
                        use_container_width=True,
                    )
                else:
                    st.markdown(
                        f"""
                        <div class="empty-state" style="padding:2rem 1.25rem;margin-top:0.5rem;">
                            <span class="empty-icon" style="font-size:1.4rem;">✦</span>
                            <span class="empty-title">Ready to explain</span>
                            <span class="empty-hint">
                                Covers problem statement, methodology,<br>
                                contributions, advantages, limitations,<br>
                                and future scope.
                            </span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
