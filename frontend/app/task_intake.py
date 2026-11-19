import streamlit as st
from datetime import date, timedelta

from app.config import WORKFLOWS
from app.api_client import APIError, create_task, create_plan


TASK_OPTIONS = {
    "offers": [
        "Competitor Offer Monitoring",
        "Discount Price Tracking",
        "Promotional Offer Extraction",
    ],
    "hotels": [
        "Hotel Price Monitoring",
        "Room Availability Tracking",
        "Competitor Hotel Comparison",
    ],
    "campaigns": [
        "Campaign Monitoring",
        "Promotional Banner Tracking",
        "Marketing Campaign Analysis",
    ],
}

OBJECTIVE_DEFAULTS = {
    "offers": "Monitor competitor offers, discounts and validity.",
    "hotels": "Monitor hotel room prices and availability.",
    "campaigns": "Monitor campaign headlines, offers and CTA changes.",
}


def render():
    st.title("Create Monitoring Task")
    st.write(
        "Configure an autonomous monitoring task for "
        "MakeMyTrip operations."
    )

    st.divider()

    # 1. Workflow selection OUTSIDE the form.
    st.subheader("1. Select Monitoring Workflow")

    workflow = st.selectbox(
        "Choose Workflow",
        options=list(WORKFLOWS.keys()),
        format_func=lambda item: WORKFLOWS[item],
        key="selected_workflow",
    )

    st.success(f"Selected workflow: {WORKFLOWS[workflow]}")

    # Task options update immediately when workflow changes.
    task_name = st.selectbox(
        "Task Name",
        options=TASK_OPTIONS[workflow],
        key=f"task_name_{workflow}",
    )

    st.divider()

    # 2. Remaining configuration.
    with st.form("task_intake_form"):

        st.subheader("2. Task Objective")

        objective = st.text_area(
            "What should the agent monitor?",
            value=OBJECTIVE_DEFAULTS[workflow],
            height=90,
            key=f"objective_{workflow}",
        )

        st.subheader("3. Website and Source Details")

        website_url = st.text_input(
            "Primary Website URL",
            placeholder="https://example.com/page",
        )

        target_domains = st.text_input(
            "Additional Source Domains (optional)",
            placeholder="example.com, competitor.com",
        )

        st.subheader("4. Monitoring Details")

        city = ""
        check_in = None
        check_out = None

        if workflow == "hotels":
            city = st.text_input(
                "Destination City",
                placeholder="Example: Goa",
            )

            col1, col2 = st.columns(2)

            with col1:
                check_in = st.date_input(
                    "Check-in Date",
                    value=date.today() + timedelta(days=7),
                    min_value=date.today(),
                )

            with col2:
                check_out = st.date_input(
                    "Check-out Date",
                    value=date.today() + timedelta(days=9),
                    min_value=date.today() + timedelta(days=1),
                )

            available_fields = [
                "name", "room", "city", "price",
                "currency", "availability",
            ]

        elif workflow == "offers":
            available_fields = [
                "name", "discount_text", "discount_type",
                "discount_value", "valid_till",
            ]

        else:
            available_fields = [
                "headline", "offer_text", "cta",
                "placement", "discount_value", "valid_text",
            ]

        expected_fields = st.multiselect(
            "Expected Data Fields",
            options=available_fields,
            default=available_fields,
        )

        st.subheader("5. Schedule")

        frequency = st.selectbox(
            "Monitoring Frequency",
            ["manual", "hourly", "daily"],
            format_func=lambda value: {
                "manual": "Manual — run when requested",
                "hourly": "Hourly",
                "daily": "Daily",
            }[value],
        )

        st.subheader("6. Completion Rules")

        completion_rule = st.text_area(
            "When should the task be considered complete?",
            value=(
                "Complete after collecting the requested fields "
                "from the target page. Report missing data and errors."
            ),
            height=80,
        )

        output_destination = st.selectbox(
            "Output Destination",
            ["Operations Dashboard", "Human Reviewer"],
        )

        submitted = st.form_submit_button(
            "Save Task Configuration",
            use_container_width=True,
        )

    if submitted:
        if not objective.strip():
            st.error("Please enter a task objective.")

        elif not website_url.strip():
            st.error("Please enter the primary website URL.")

        elif not website_url.startswith(("http://", "https://")):
            st.error("Website URL must start with http:// or https://.")

        elif workflow == "hotels" and not city.strip():
            st.error("Please enter the destination city.")

        elif workflow == "hotels" and check_out <= check_in:
            st.error("Check-out must be after check-in.")

        elif not expected_fields:
            st.error("Please select at least one expected data field.")

        else:
            # The backend TaskCreate schema requires at least one target domain.
            # Store the website hostname and any additional source domains.
            from urllib.parse import urlparse

            primary_host = urlparse(website_url.strip()).netloc.lower()
            if primary_host.startswith("www."):
                primary_host = primary_host[4:]

            domains = [primary_host]
            for item in target_domains.split(","):
                item = item.strip()
                if not item:
                    continue
                parsed = urlparse(item if "://" in item else f"//{item}")
                domain = (parsed.netloc or parsed.path).lower().strip("/")
                if domain.startswith("www."):
                    domain = domain[4:]
                if domain and domain not in domains:
                    domains.append(domain)

            task_payload = {
                "name": task_name.strip(),
                "objective": objective.strip(),
                "target_domains": domains,
                "frequency": frequency,
                "expected_fields": expected_fields,
            }

            try:
                created_task = create_task(task_payload)

                plan_payload = {
                    "task_id": created_task["id"],
                    "steps": [
                        {
                            "action": "open_page",
                            "workflow": workflow,
                            "url": website_url.strip()
                        }
                    ],
                    "extraction_schema": {
                        "expected_fields": expected_fields
                    },
                    "requires_approval": True
                }

                created_plan = create_plan(plan_payload)

                task_draft = {
                    "workflow": workflow,
                    "task_name": task_name,
                    "objective": objective.strip(),
                    "url": website_url.strip(),
                    "target_domains": domains,
                    "expected_fields": expected_fields,
                    "frequency": frequency,
                    "completion_rule": completion_rule.strip(),
                    "output_destination": output_destination,
                    "task_id": created_task.get("id"),
                    "backend_status": created_task.get("status"),
                }

                if workflow == "hotels":
                    task_draft["city"] = city.strip()
                    task_draft["check_in"] = check_in.isoformat()
                    task_draft["check_out"] = check_out.isoformat()

                st.session_state["task_draft"] = task_draft
                st.session_state["created_task"] = created_task
                st.session_state["created_plan"] = created_plan
                st.session_state["plan_id"] = created_plan["id"]
                st.session_state.pop("current_plan", None)
                st.session_state.pop("loaded_plan_id", None)
                st.session_state.pop("approved_plan", None)
                st.session_state["plan_approved"] = False
                st.success(
                    f"Task and plan created successfully! "
                    f"Task ID: {created_task.get('id')} | "
                    f"Plan ID: {created_plan.get('id')}"
                )
            except APIError as error:
                st.error(f"Could not create task in the backend: {error}")



    saved_draft = st.session_state.get("task_draft")

    if saved_draft and saved_draft.get("workflow") == workflow:
        st.divider()
        st.subheader("Task Configuration Preview")
        st.json(saved_draft)

        if saved_draft.get("task_id") is not None:
            st.success(f"Backend Task ID: {saved_draft['task_id']}")
            st.caption(f"Backend status: {saved_draft.get('backend_status', 'created')}")
        else:
            st.info("This configuration has not yet been created in the backend.")


if __name__ == "__main__":
    render()