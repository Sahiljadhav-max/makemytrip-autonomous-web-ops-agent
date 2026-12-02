import time
import streamlit as st

from app.api_client import (
    get_run,
    get_run_result,
    start_run,
    get_ai_run_result,
    get_plan,
    resume_auth,
    APIError,
)
from app.config import TERMINAL_STATES, POLL_INTERVAL_SECONDS


FAILURE_MESSAGES = {
    "policy_restriction": "This website is not on the approved list, so it was not opened.",
    "source_unavailable": "The page could not be opened. It may be down, missing or timed out.",
    "layout_changed": "The page opened, but its layout may have changed.",
    "extraction_failed": "The website opened, but the system could not extract the required data.",
    "model_response_invalid": "The AI model returned an invalid response. Please try the run again.",
    "unknown_workflow": "This workflow does not exist.",
    "unexpected_error": "Something went wrong. Check the error details.",
}


def get_id(response):
    if not isinstance(response, dict):
        return None

    for key in ("id", "run_id"):
        if response.get(key) is not None:
            return response[key]

    for nested_key in ("data", "run"):
        nested = response.get(nested_key)
        if isinstance(nested, dict):
            for key in ("id", "run_id"):
                if nested.get(key) is not None:
                    return nested[key]

    return None


def show_records(records):
    st.subheader("Extracted Records")

    if not isinstance(records, list) or not records:
        st.info("No extracted records are available.")
        return

    for index, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            continue

        needs_review = record.get("needs_review", False)

        with st.expander(f"Record {index}", expanded=index == 1):

            if needs_review:
                st.warning("Needs Review")
            else:
                st.success("Review not required")

            for key, value in record.items():
                if key.endswith("_norm"):
                    continue

                if key == "confidence" and value is not None:
                    try:
                        value = f"{float(value):.2f}"
                    except (TypeError, ValueError):
                        pass

                st.write(
                    f"{key.replace('_', ' ').title()}:",
                    value,
                )


def show_changes(changes):
    st.subheader("Detected Changes")

    if not isinstance(changes, list) or not changes:
        st.info("No detected changes are available.")
        return

    changed = []
    needs_human = []
    ignored = []

    for item in changes:
        if not isinstance(item, dict):
            continue

        kind = str(item.get("kind", "")).lower()
        confidence = item.get("confidence")

        try:
            low_confidence = (
                confidence is not None and float(confidence) < 0.7
            )
        except (TypeError, ValueError):
            low_confidence = False

        if kind in ("noise", "formatting", "unchanged"):
            ignored.append(item)
        elif kind == "missing_data" or low_confidence:
            needs_human.append(item)
        else:
            changed.append(item)

    def change_name(item):
        return item.get("entity") or item.get("name") or "Unnamed change"

    if changed:
        st.markdown("### What changed")
        for item in changed:
            st.write(
                f"{change_name(item)} — "
                f"{item.get('detail', 'No details provided')}"
            )
            st.caption(f"Type: {item.get('kind', 'Unknown')}")

    if needs_human:
        st.markdown("### Needs a human")
        for item in needs_human:
            st.warning(
                f"{change_name(item)}: "
                f"{item.get('detail', 'Review required')}"
            )

    if ignored:
        with st.expander(f"Ignored changes ({len(ignored)})"):
            for item in ignored:
                st.write(
                    f"{change_name(item)} — "
                    f"{item.get('detail', 'No details')}"
                )

    if not changed and not needs_human and not ignored:
        st.info("No changes to display.")


def show_failure(run):
    failure_reason = run.get("failure_reason")

    if not failure_reason:
        return

    st.error("Automation failed.")

    if isinstance(failure_reason, dict):
        error_type = failure_reason.get(
            "error_type",
            run.get("error_type", "unexpected_error"),
        )
        detail = failure_reason.get("detail", str(failure_reason))

    else:
        failure_text = str(failure_reason)

        if ":" in failure_text:
            error_type, detail = failure_text.split(":", 1)
            error_type = error_type.strip()
            detail = detail.strip()
        else:
            error_type = run.get("error_type", failure_text.strip())
            detail = failure_text

    st.markdown("What happened?")
    st.write(
        FAILURE_MESSAGES.get(
            error_type,
            "The automation could not finish successfully.",
        )
    )

    st.markdown("Technical details")
    st.write(detail)
    st.caption(f"Error type: {error_type}")

    st.info(
        "Check the source website and task configuration before "
        "starting another run."
    )


def monitor_run(run_id):

    status_area = st.empty()
    progress_area = st.empty()
    activity_area = st.empty()

    with st.spinner("Monitoring automation run..."):

        while True:
            try:
                run = get_run(str(run_id))

                if not isinstance(run, dict):
                    st.error("Unexpected response from the backend.")
                    return

                st.session_state["latest_run"] = run

                state = str(run.get("state", "unknown")).lower()

                status_area.info(
                    f"Run ID: {run_id} | Status: {state.upper()}"
                )

                progress_values = {
                    "created": 5,
                    "running": 30,
                    "waiting_auth": 30,
                    "extracting": 60,
                    "comparing": 85,
                    "completed": 100,
                    "pending_review": 100,
                    "failed": 100,
                }

                progress_area.progress(
                    progress_values.get(state, 0),
                    text=f"Execution progress: {state.title()}",
                )

                with activity_area.container():
                    st.subheader("Browser Activity")

                    steps = run.get("step_log", [])

                    if steps:
                        for step in steps:
                            if isinstance(step, dict):
                                st.write(
                                    f"{step.get('state', 'Update')} "
                                    f"— {step.get('message', '')}"
                                )

                                if step.get("time"):
                                    st.caption(step["time"])
                    else:
                        st.info("No activity logs available yet.")

                if state in TERMINAL_STATES or state == "waiting_auth":
                    break

                time.sleep(POLL_INTERVAL_SECONDS)

            except APIError as error:
                status_area.error(str(error))
                return

    if state == "waiting_auth":
        st.warning("Authentication needed. Complete login/signup in the open Playwright browser, then click Continue.")
        if st.button("Continue after login", key=f"resume_auth_{run_id}", type="primary"):
            try:
                resume_auth(run_id)
                st.session_state["active_monitor_run_id"] = str(run_id)
                st.session_state["resume_auth_message"] = (
                    f"Continue signal sent for Run {run_id}. Monitoring resumed execution."
                )
                st.rerun()
            except APIError as error:
                st.error(str(error))
        return

    st.divider()
    st.subheader("Run Summary")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Run ID", str(run.get("id", run_id)))

    with col2:
        st.metric(
            "Workflow",
            str(run.get("workflow", "Not provided")).title(),
        )

    with col3:
        st.metric("Final Status", state.upper())

    if state == "completed":
        st.success("Automation completed successfully.")
    elif state == "pending_review":
        st.warning("Automation finished. Human review is required.")
    elif state == "failed":
        show_failure(run)

    st.divider()
    st.subheader("Detailed Results")

    try:
        with st.spinner("Loading extracted results..."):
            result = get_run_result(str(run_id))

        if not isinstance(result, dict):
            st.info("The backend returned no detailed result.")
            return

        if result.get("baseline"):
            st.success("Baseline saved. Run again to see changes.")

        records = result.get("records", [])

        source_url = result.get("url")

        if not source_url and records:
            first_record = records[0]
            if isinstance(first_record, dict):
                source_url = first_record.get("source_url")

        st.write("Source URL:", source_url or "Not provided")

        show_records(records)

        st.divider()

        show_changes(result.get("changes", []))

        if result.get("report"):
            st.divider()
            st.subheader("Automation Report")
            st.write(result["report"])

    except APIError as error:
        st.info("Detailed results are not available yet.")
        st.caption(str(error))

    try:
        ai = get_ai_run_result(str(run_id))
        if isinstance(ai, dict) and ai.get("ai_available"):
            st.divider()
            st.subheader("AI Reasoning & Completion Report")
            if ai.get("final_status"):
                st.write("AI result status:", ai["final_status"])
            if ai.get("report_text"):
                st.text_area("AI Operations Report", ai["report_text"], height=350)
            with st.expander("AI reasoning and completion details"):
                st.json({"reasoning": ai.get("reasoning"), "completion": ai.get("completion")})
    except APIError as error:
        st.caption(f"AI report unavailable: {error}")


def render():
    st.title("Run Monitor & Results")
    st.write("Start an approved plan or inspect an existing run.")
    st.divider()

    st.subheader("Monitor Existing Run")
    existing_id = st.text_input(
        "Existing Run ID",
        value=str(st.session_state.get("last_run_id", "")),
        placeholder="For example: 7 (Hotels) or 8 (Campaigns)",
    )
    if st.button("Load Existing Run", use_container_width=True):
        if existing_id.strip().isdigit():
            st.session_state["last_run_id"] = existing_id.strip()
            st.session_state["active_monitor_run_id"] = existing_id.strip()
            st.rerun()
        else:
            st.warning("Enter a numeric Run ID.")

    st.divider()
    st.subheader("Start Approved Plan")
    plan_input = st.text_input(
        "Plan ID",
        value=str(st.session_state.get("plan_id", "")),
        placeholder="For example: 5 (Hotels) or 6 (Campaigns)",
    )
    if st.button("Start New Run", type="primary", use_container_width=True):
        if not plan_input.strip().isdigit():
            st.warning("Enter a numeric Plan ID.")
            return
        try:
            plan = get_plan(plan_input.strip())
            if not plan.get("approved"):
                st.error("This plan is not approved. Review it on the Plan Review page first.")
                return
            st.session_state["plan_id"] = plan_input.strip()
            # POST /api/runs already schedules the background execution.
            response = start_run({"plan_id": int(plan_input.strip())})
            run_id = get_id(response)
            if run_id is None:
                st.error("Backend did not return a Run ID.")
                st.json(response)
                return
            st.session_state["last_run_id"] = str(run_id)
            st.session_state["active_monitor_run_id"] = str(run_id)
            st.rerun()
        except APIError as error:
            st.error(f"Could not start run: {error}")

    # Render the selected run outside button handlers so Streamlit reruns
    # (including Continue after login) do not discard the monitor.
    active_run_id = st.session_state.get("active_monitor_run_id")
    if active_run_id:
        st.divider()
        message = st.session_state.pop("resume_auth_message", None)
        if message:
            st.success(message)
        monitor_run(active_run_id)


if __name__ == "__main__":
    render()
