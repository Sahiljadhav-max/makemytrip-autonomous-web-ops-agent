import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from app.api_client import check_backend, APIError

from components import (
    render_header,
    render_sidebar,
)


st.set_page_config(
    page_title="MakeMyTrip | Operations Center",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# Load application styling
PROJECT_DIR = Path(__file__).resolve().parents[1]
CSS_FILE = PROJECT_DIR / "styles" / "style.css"

if CSS_FILE.exists():
    st.markdown(
        f"<style>{CSS_FILE.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True,
    )


# Professional application header
render_header()


# Reusable sidebar navigation
page = render_sidebar()


# Backend connection status
with st.sidebar:
    st.divider()

    if st.button(
        "Check Backend Connection",
        use_container_width=True,
    ):
        try:
            response = check_backend()
            st.success("Backend connected successfully!")
            st.json(response)

        except APIError as error:
            st.error(str(error))


# Application page routing
if page == "Task Intake":
    from app.task_intake import render
    render()

elif page == "Plan Review":
    from app.plan_review import render
    render()

elif page == "Run Monitor & Results":
    from app.run_monitor import render
    render()

elif page == "Reviewer":
    from app.reviewer import render
    render()

elif page == "Operations Dashboard":
    from dashboard.overview import render
    render()


# Application footer
st.divider()

st.caption(
    "MakeMyTrip Autonomous Web Operations Agent "
    "| Competitor Offers • Hotel Pricing • Campaign Monitoring"
)