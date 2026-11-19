
import streamlit as st


def render_status_badge(status="Connected"):
    status = str(status).strip().lower()

    if status in ["connected", "success", "completed", "online"]:
        color = "#16a34a"
        label = status.title()

    elif status in ["running", "processing", "pending"]:
        color = "#d97706"
        label = status.title()

    elif status in ["error", "failed", "disconnected", "offline"]:
        color = "#dc2626"
        label = status.title()

    else:
        color = "#64748b"
        label = status.title()

    st.markdown(
        f"""
        <span style="
            background-color: {color}20;
            color: {color};
            border: 1px solid {color};
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 13px;
            font-weight: 600;
        ">
            ● {label}
        </span>
        """,
        unsafe_allow_html=True
    )
