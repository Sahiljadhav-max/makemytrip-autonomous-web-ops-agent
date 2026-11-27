import streamlit as st

from app.api_client import get_plan, get_tasks, approve_plan, APIError


def show_value(label, value):
    st.markdown(f"{label}")
    st.write(value if value not in (None, "") else "Not provided")


def load_saved_plan():
    plan_id = st.session_state.get("plan_id")

    if not plan_id:
        return

    try:
        with st.spinner("Loading generated automation plan..."):
            plan = get_plan(str(plan_id))

        if isinstance(plan, dict):
            st.session_state["current_plan"] = plan
            st.session_state["loaded_plan_id"] = str(plan_id)
        else:
            st.error("Unexpected plan response from backend.")

    except APIError as error:
        st.error(f"Could not load plan: {error}")


def render():

    st.title("Plan Review")
    st.write(
        "Review the agent's proposed browser automation plan "
        "before approving execution."
    )

    st.divider()

    st.subheader("Automation Plan")

    # Automatically use Plan ID created by Task Intake.
    saved_plan_id = st.session_state.get("plan_id")

    if saved_plan_id:
        st.success(f"Generated Plan ID: {saved_plan_id}")

        if (
            st.session_state.get("loaded_plan_id")
            != str(saved_plan_id)
        ):
            load_saved_plan()

    else:
        st.info(
            "No generated Plan ID found. Create a task first "
            "from the Task Intake page."
        )

    col1, col2 = st.columns([3, 1])

    with col1:
        plan_id = st.text_input(
            "Plan ID",
            value=str(saved_plan_id) if saved_plan_id else "",
            placeholder="Enter your generated Plan ID",
        )

    with col2:
        st.write("")
        st.write("")
        load_clicked = st.button(
            "Load Plan",
            use_container_width=True,
        )

    if load_clicked:

        if not plan_id.strip():
            st.warning("Please enter a Plan ID.")

        else:
            try:
                with st.spinner("Loading automation plan..."):
                    plan = get_plan(plan_id.strip())

                if not isinstance(plan, dict):
                    st.error("Unexpected plan response from backend.")

                else:
                    st.session_state["current_plan"] = plan
                    st.session_state["loaded_plan_id"] = plan_id.strip()
                    st.session_state["plan_id"] = plan_id.strip()
                    st.session_state.pop("approved_plan", None)
                    st.success("Plan loaded successfully!")
                    st.rerun()

            except APIError as error:
                st.error(str(error))

    plan = st.session_state.get("current_plan")

    if not plan:
        st.info("Load a generated plan to review its details.")
        return
    # Load the task connected to this plan.
    task = {}

    try:
        tasks = get_tasks()
        plan_task_id = plan.get("task_id")

        task = next(
            (
                item for item in tasks
                if item.get("id") == plan_task_id
            ),
            {}
        )

    except APIError as error:
        st.error(f"Could not load task details: {error}")

    st.divider()

    # PLAN OVERVIEW
    st.subheader("1. Plan Overview")

    plan_identifier = (
        plan.get("id")
        or plan.get("plan_id")
        or st.session_state.get("plan_id")
        or "N/A"
    )

    steps = plan.get("steps") or []

    first_step = (
        steps[0]
        if steps and isinstance(steps[0], dict)
        else {}
    )

    workflow = first_step.get("workflow", "Not provided")

    status = (
        "Approved"
        if plan.get("approved")
        else "Awaiting Approval"
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Plan ID", str(plan_identifier))

    with col2:
        st.metric(
            "Workflow",
            str(workflow).replace("_", " ").title(),
        )

    with col3:
        st.metric(
            "Plan Status",
            str(status).replace("_", " ").title(),
        )

    # TASK DETAILS
    st.subheader("2. Task Details")

    show_value("Objective", task.get("objective"))

    show_value(
        "Target URL",
        first_step.get("url")
    )

    show_value(
        "Frequency",
        task.get("frequency")
    )

    # EXECUTION STEPS
    st.divider()
    st.subheader("3. Browser Automation Steps")

    steps = (
        plan.get("steps")
        or plan.get("browser_steps")
        or plan.get("actions")
        or []
    )

    if isinstance(steps, list) and steps:
        for index, step in enumerate(steps, start=1):
            with st.expander(f"Step {index}", expanded=True):
                if isinstance(step, dict):
                    st.write(
                        step.get("description")
                        or step.get("action")
                        or step.get("name")
                        or step
                    )
                else:
                    st.write(step)
    else:
        st.info("No separate execution steps were provided.")

    # EXTRACTION SCHEMA
    st.divider()
    st.subheader("4. Data Extraction Fields")

    extraction_schema = plan.get("extraction_schema") or {}

    fields = []

    if isinstance(extraction_schema, dict):
        fields = extraction_schema.get("expected_fields")

        if fields is None:
            fields = extraction_schema

    if isinstance(fields, list) and fields:
        st.write(", ".join(str(field) for field in fields))
    elif isinstance(fields, dict) and fields:
        st.json(fields)
    else:
        st.info("No extraction fields were provided.")

    # RISKS AND SAFETY
    st.divider()
    st.subheader("5. Risks and Safety Checks")

    risks = plan.get("risks") or plan.get("warnings") or []

    safety = (
        plan.get("safety_checks")
        or plan.get("allowed_tools")
        or []
    )

    if risks:
        if isinstance(risks, list):
            for risk in risks:
                st.warning(str(risk))
        else:
            st.warning(str(risks))
    else:
        st.info("No risk details were provided by the backend.")

    if safety:
        st.markdown("Safety checks / allowed tools")
        if isinstance(safety, list):
            for item in safety:
                st.write(f"• {item}")
        else:
            st.write(safety)

    with st.expander("View complete backend plan"):
        st.json(plan)

    # APPROVAL
    st.divider()
    st.subheader("6. Human Approval")

    st.warning(
        "Only approve after checking the target website, "
        "steps, extraction fields and safety conditions."
    )

    if plan.get("approved") is True:
        st.session_state["approved_plan"] = plan
        st.session_state["plan_approved"] = True

        st.success("This plan has been approved.")
        st.json(plan)
        return

    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "Approve Plan",
            type="primary",
            use_container_width=True,
        ):
            try:
                if plan_identifier == "N/A":
                    st.error("The plan ID is missing.")

                else:
                    with st.spinner("Approving plan..."):
                        result = approve_plan(plan_identifier)

                    st.session_state["approved_plan"] = result
                    st.session_state["plan_approved"] = True

                    st.session_state["approval_success"] = True
                    st.rerun()

            except APIError as error:
                st.error(str(error))

    with col2:
        if st.button(
            "Clear Plan",
            use_container_width=True,
        ):
            st.session_state.pop("current_plan", None)
            st.session_state.pop("approved_plan", None)
            st.session_state.pop("loaded_plan_id", None)
            st.session_state.pop("plan_approved", None)
            st.rerun()


if __name__ == "__main__":
    render()