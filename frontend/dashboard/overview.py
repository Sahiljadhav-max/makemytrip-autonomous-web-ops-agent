import streamlit as st

from app.api_client import get_dashboard_stats, APIError


def render():
    st.title("Operations Dashboard")

    st.write(
        "Monitor automation performance, failures, "
        "and human review activity."
    )

    st.divider()

    # Load live backend statistics
    try:
        stats = get_dashboard_stats()
    except APIError as error:
        st.error(f"Could not load dashboard statistics: {error}")
        return

    # -----------------------------
    # Automation Performance
    # -----------------------------
    st.subheader("Automation Performance")

    runs_per_state = stats.get("runs_per_state", {})
    feedback = stats.get("feedback_per_decision", {})

    completed_runs = runs_per_state.get("completed", 0)
    failed_runs = runs_per_state.get("failed", 0)

    low_confidence_share = (
        float(stats.get("needs_review_share", 0)) * 100
    )

    reviewer_decisions = sum(feedback.values())

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Completed Runs", completed_runs)
    col2.metric("Failed Runs", failed_runs)
    col3.metric(
        "Low-Confidence Share",
        f"{low_confidence_share:.1f}%"
    )
    col4.metric("Reviewer Decisions", reviewer_decisions)

    st.divider()

    # -----------------------------
    # Failure Analysis
    # -----------------------------
    st.subheader("Failure Analysis")

    failure_reasons = stats.get(
        "runs_per_failure_reason",
        {}
    )

    if failure_reasons:
        for reason, count in failure_reasons.items():
            st.write(f"**{reason}:** {count}")
    else:
        st.success("No recorded automation failures.")

    st.divider()

    # -----------------------------
    # Human Review Activity
    # -----------------------------
    st.subheader("Human Review Activity")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Accepted Changes",
            feedback.get("accepted", 0)
        )

    with col2:
        st.metric(
            "Rejected Changes",
            feedback.get("rejected", 0)
        )

    with col3:
        st.metric(
            "Corrected Changes",
            feedback.get("corrected", 0)
        )

    st.divider()

    # -----------------------------
    # Data Overview
    # -----------------------------
    st.subheader("Data Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Runs",
        stats.get("runs_total", 0)
    )

    col2.metric(
        "Extracted Records",
        stats.get("records_total", 0)
    )

    col3.metric(
        "Records Needing Review",
        stats.get("records_needs_review", 0)
    )

    st.divider()

    # -----------------------------
    # Refresh
    # -----------------------------
    if st.button(
        "Refresh Dashboard",
        type="primary",
        use_container_width=True
    ):
        st.rerun()


if __name__ == "__main__":
    render()