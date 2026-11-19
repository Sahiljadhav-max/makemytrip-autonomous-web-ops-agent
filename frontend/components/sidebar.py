import streamlit as st


def render_sidebar():

    with st.sidebar:

        st.title("✈️ MakeMyTrip")
        st.caption("Operations Center")

        st.divider()

        page = st.radio(
            "MAIN MENU",
            [
                "Operations Dashboard",
                "Task Intake",
                "Plan Review",
                "Run Monitor & Results",
                "Reviewer",
            ],
            key="main_navigation",
        )

        st.divider()

        st.caption("Autonomous Agent v1.0")

    return page