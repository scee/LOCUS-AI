
import base64
from pathlib import Path

import streamlit as st


# ============================================================
# 01. CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent

ICON_PATH = PROJECT_ROOT / "assets" / "icon.svg"
CSS_PATH = PROJECT_ROOT / "styles" / "main.css"

st.set_page_config(
    page_title="LOCUS AI | Territorial Intelligence",
    page_icon=str(ICON_PATH) if ICON_PATH.exists() else "LAI*",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# 02. LOAD STYLES
# ============================================================

if CSS_PATH.exists():
    st.markdown(
        f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True,
    )


# ============================================================
# 03. THEME SYSTEM
# ============================================================

if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = True


DARK_THEME = {
    "color-scheme": "dark",

    # Brand
    "primary": "#00B8D9",
    "primary-hover": "#0095B3",
    "primary-soft": "rgba(0, 184, 217, 0.12)",
    "primary-border": "rgba(0, 184, 217, 0.30)",

    # Backgrounds
    "bg": "#0B1117",
    "surface": "#111B24",
    "surface-alt": "#182630",
    "surface-hover": "#1D303C",

    # Typography
    "text": "#E8EEF2",
    "muted": "#91A0AC",
    "subtle": "#647481",

    # Borders
    "border": "#263640",
    "border-strong": "#354956",

    # Inputs
    "input-bg": "#111B24",

    # Shadows
    "shadow": "0 8px 28px rgba(0, 0, 0, 0.18)",

    # Status
    "success": "#27B980",
    "warning": "#E5A000",
    "danger": "#E05A67",

    # Charts
    "chart-grid": "#263640",
    "chart-text": "#91A0AC",
    "chart-tooltip-bg": "#111B24",
}


LIGHT_THEME = {
    "color-scheme": "light",

    # Brand
    "primary": "#0095B3",
    "primary-hover": "#007F99",
    "primary-soft": "rgba(0, 149, 179, 0.09)",
    "primary-border": "rgba(0, 149, 179, 0.28)",

    # Backgrounds
    "bg": "#F4F7F9",
    "surface": "#FFFFFF",
    "surface-alt": "#EDF2F5",
    "surface-hover": "#E5EEF2",

    # Typography
    "text": "#172630",
    "muted": "#657786",
    "subtle": "#8998A5",

    # Borders
    "border": "#DCE5EA",
    "border-strong": "#C6D4DC",

    # Inputs
    "input-bg": "#FFFFFF",

    # Shadows
    "shadow": "0 8px 28px rgba(16, 24, 32, 0.05)",

    # Status
    "success": "#16865B",
    "warning": "#A66D00",
    "danger": "#C53F50",

    # Charts
    "chart-grid": "#DCE5EA",
    "chart-text": "#657786",
    "chart-tooltip-bg": "#FFFFFF",
}


theme = DARK_THEME if st.session_state.dark_mode else LIGHT_THEME

theme_css = "\n".join(
    f"--locus-{key}: {value};"
    for key, value in theme.items()
)

st.markdown(
    f"""
    <style>
        :root {{
            {theme_css}
        }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# 04. SIDEBAR BRAND
# ============================================================

if ICON_PATH.exists():
    icon_base64 = base64.b64encode(
        ICON_PATH.read_bytes()
    ).decode("utf-8")

    st.sidebar.markdown(
        f"""
        <div class="locus-brand">
            <img
                src="data:image/svg+xml;base64,{icon_base64}"
                alt="LOCUS AI"
                class="locus-brand-logo"
            />
            <div class="locus-brand-description">
                TERRITORIAL INTELLIGENCE
            </div>
            <div class="locus-brand-line"></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    st.sidebar.markdown(
        """
        <div class="locus-brand">
            <div class="locus-brand-name">
                <span>LOCUS</span>
                <span class="brand-ai">AI</span>
                <span class="brand-indicator"></span>
            </div>
            <div class="locus-brand-description">
                TERRITORIAL INTELLIGENCE
            </div>
            <div class="locus-brand-line"></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# 05. THEME CONTROL
# ============================================================

st.sidebar.markdown(
    '<div class="sidebar-section-label">PREFERENCES</div>',
    unsafe_allow_html=True,
)

st.sidebar.toggle(
    "Dark Mode",
    key="dark_mode",
    help="Switch between dark and light appearance.",
)

st.sidebar.markdown(
    """
    <div class="sidebar-footer">
        <span class="sidebar-footer-dot"></span>
        LOCUS AI <span>·</span> TERRITORIAL PLATFORM
    </div>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# 06. NAVIGATION
# ============================================================

pages = {
    "OVERVIEW": [
        st.Page(
            "pages/dashboard.py",
            title="Dashboard",
            icon=":material/dashboard:",
            default=True,
        ),
    ],

    "TERRITORIAL EXPLORATION": [
        st.Page(
            "pages/territorial_intelligence.py",
            title="Territorial Intelligence",
            icon=":material/analytics:",
        ),
        st.Page(
            "pages/territorial_explorer.py",
            title="Territorial Explorer",
            icon=":material/map:",
        ),
        st.Page(
            "pages/comparisons.py",
            title="Comparisons",
            icon=":material/compare_arrows:",
        ),
    ],

    "ANALYTICS & MODELLING": [
        st.Page(
            "pages/statistical_analysis.py",
            title="Statistical Analysis",
            icon=":material/query_stats:",
        ),
        st.Page(
            "pages/clustering.py",
            title="Clustering",
            icon=":material/hub:",
        ),
        st.Page(
            "pages/predictions.py",
            title="Predictions",
            icon=":material/insights:",
        ),
    ],
}


# ============================================================
# 07. RUN APPLICATION
# ============================================================

pg = st.navigation(
    pages,
    position="sidebar",
    expanded=True,
)

pg.run()
