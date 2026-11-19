import streamlit as st


def render_header():
    st.markdown(
        """
        <div class="main-header">
            <h1>MakeMyTrip</h1>
            <p>Autonomous Web Operations Agent</p>
            <span style="
                display:inline-block;
                margin-top:12px;
                padding:6px 12px;
                background:#ff6b00;
                color:white;
                border-radius:20px;
                font-size:12px;
                font-weight:bold;
            ">
                OPERATIONS CONTROL CENTER
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )