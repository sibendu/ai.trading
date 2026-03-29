import streamlit as st
from db import init_db

# Initialize database on first run
init_db()

st.set_page_config(
    page_title="Trading Manager",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Hide Streamlit default header/menu elements
st.markdown("""
    <style>
        /* Remove top padding from main content area */
        .block-container {
            padding-top: 1rem;
            padding-bottom: 0rem;
        }
        
        /* Remove the blank space at top of page */
        [data-testid="stAppViewContainer"] > .main {
            padding-top: 0rem;
        }

        /* Reduce header height if still visible */
        [data-testid="stHeader"] {
            height: 0rem;
        }
        [data-testid="stSidebarNav"] {display: none;}
        /* Narrow sidebar */
        [data-testid="stSidebar"] { min-width: 180px !important; max-width: 180px !important; width: 180px !important; }
    </style>
""", unsafe_allow_html=True)

# --- Sidebar Navigation ---
st.sidebar.title("Trading Manager")

page = st.sidebar.radio(
    "Navigation",
    ["Portfolio", "Trades", "Analytics", "Stock Master", "Codes"],
    label_visibility="collapsed",
)

# --- Render Page ---
if page == "Portfolio":
    from pages.dashboard import render
elif page == "Trades":
    from pages.trades import render
elif page == "Analytics":
    from pages.analytics import render
elif page == "Stock Master":
    from pages.stock_master import render
elif page == "Codes":
    from pages.codes import render

render()
