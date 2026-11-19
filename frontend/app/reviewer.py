import streamlit as st

from app.api_client import (
    get_run_result,
    submit_feedback,
    APIError,
)


def render():
    st.title("Human Review Center")

    st.write(
        "Review automation changes and decide whether "
        "to accept, reject, or correct each proposed change."
    )

    st.divider()

    reviewer = st.text_input(
        "Reviewer Name",
        placeholder="Enter your name",
        key="reviewer_name",
    )

    default_run_id = st.session_state.get("last_run_id", "")

    run_id = st.text_input(
        "Enter Run ID",
        value=str(default_run_id),
        placeholder="Example: 1",
    )

    if st.button("Load Changes", type="primary"):

        if not run_id.strip():
            st.warning("Please enter a Run ID.")

        else:
            try:
                with st.spinner("Loading changes..."):
                    result = get_run_result(run_id.strip())

                if not isinstance(result, dict):
                    st.error("Unexpected response from backend.")
                else:
                    st.session_state["review_result"] = result
                    st.session_state["review_run_id"] = run_id.strip()
                    st.session_state.pop("review_submitted", None)

                    st.success("Changes loaded successfully!")
                    st.rerun()

            except APIError as error:
                st.error(str(error))

    result = st.session_state.get("review_result")

    if not result:
        st.info("Enter a Run ID to load changes for review.")
        return

    changes = result.get("changes", [])
    current_run_id = st.session_state.get("review_run_id")

    st.divider()
    st.subheader("Detected Changes")

    if not changes:
        st.info("No changes are available for review.")
        return

    for index, change in enumerate(changes):

        if not isinstance(change, dict):
            continue

        change_name = (
            change.get("entity")
            or change.get("name")
            or f"Change {index + 1}"
        )

        confidence = change.get("confidence")

        st.markdown(f"### {change_name}")

        st.write(
            change.get("detail", "No details available.")
        )

        if confidence is not None:
            try:
                st.caption(
                    f"Type: {change.get('kind', 'Unknown')} | "
                    f"Confidence: {float(confidence):.2f}"
                )
            except (TypeError, ValueError):
                st.caption(
                    f"Type: {change.get('kind', 'Unknown')} | "
                    "Confidence: Not available"
                )

        note = st.text_input(
            "Reviewer note / correction",
            key=f"review_note_{current_run_id}_{index}",
            placeholder="Enter your reason or corrected information",
        )

        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button(
                "Accept",
                key=f"accept_{current_run_id}_{index}",
                use_container_width=True,
            ):
                send_decision(
                    current_run_id,
                    change.get("id"),
                    reviewer,
                    "accepted",
                    note,
                )

        with col2:
            if st.button(
                "Reject",
                key=f"reject_{current_run_id}_{index}",
                use_container_width=True,
            ):
                send_decision(
                    current_run_id,
                    change.get("id"),
                    reviewer,
                    "rejected",
                    note,
                )

        with col3:
            if st.button(
                "Correct",
                key=f"correct_{current_run_id}_{index}",
                use_container_width=True,
            ):
                if not note.strip():
                    st.warning(
                        "Enter the corrected information first."
                    )
                else:
                    send_decision(
                        current_run_id,
                        change.get("id"),
                        reviewer,
                        "corrected",
                        note,
                    )

        st.divider()


def send_decision(
    run_id,
    comparison_id,
    reviewer,
    decision,
    note,
):
    if not reviewer.strip():
        st.warning("Please enter the reviewer name.")
        return

    try:
        # Run ID is numeric in the API contract example.
        api_run_id = int(run_id)

    except (TypeError, ValueError):
        st.error("Run ID must be a valid number.")
        return

    payload = {
        "run_id": api_run_id,
        "comparison_id": comparison_id,
        "reviewer": reviewer.strip(),
        "decision": decision,
        "note": note.strip(),
    }

    try:
        with st.spinner("Submitting your decision..."):
            response = submit_feedback(payload)

        st.success(
            f"Feedback submitted successfully: {decision}"
        )

    except APIError as error:
        st.error(f"Feedback submission failed: {error}")
        st.warning(
            "If this returns 422, the backend feedback schema "
            "must be checked against these five payload fields."
        )


if __name__ == "__main__":
    render()