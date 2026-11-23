from typing import Literal
from pydantic import BaseModel, Field

from agents import config
from agents.llm.deepseek_client import call_deepseek_structured


class PlanStep(BaseModel):
    step_number: int
    action: str
    workflow: Literal["offers", "hotels", "campaigns"]
    url: str
    description: str


class GeneratedPlan(BaseModel):
    objective_summary: str
    steps: list[PlanStep] = Field(min_length=1)
    extraction_schema: dict
    requires_approval: bool = False
    risk_warnings: list[str] = []


def generate_ai_plan(
    objective: str,
    target_domains: list[str],
    expected_fields: list[str] | None = None,
    url_hint: str = "",
) -> dict:
    """Generate a structured execution plan using DeepSeek.

    Returns:
      {"ok": True, "plan": <dict matching backend PlanCreate>}
    or:
      {"ok": False, "error_type": <str>, "detail": <str>}
    """
    allowed = sorted(config.allowed_domains())
    system_prompt = (
        "You are the MakeMyTrip Operations Planner Agent. "
        "Convert the user's web monitoring objective into a safe, structured browser execution plan. "
        "Rules:\n"
        "1. Pick the matching workflow from: 'offers', 'hotels', or 'campaigns'.\n"
        "2. Every step MUST include 'workflow' and a valid 'url' within the allowed_domains.\n"
        "3. Set requires_approval=true if the task involves sensitive pricing, unfamiliar domains, or high-impact changes.\n"
        "4. Populate extraction_schema with the expected fields and their data types."
    )

    user_payload = {
        "objective": objective,
        "requested_domains": target_domains,
        "allowed_domains": allowed,
        "expected_fields": expected_fields or [],
        "url_hint": url_hint,
    }

    res = call_deepseek_structured(system_prompt, user_payload, GeneratedPlan)
    if not res["ok"]:
        return res

    plan_obj: GeneratedPlan = res["data"]
    return {
        "ok": True,
        "plan": {
            "objective_summary": plan_obj.objective_summary,
            "steps": [step.model_dump() for step in plan_obj.steps],
            "extraction_schema": plan_obj.extraction_schema,
            "requires_approval": plan_obj.requires_approval,
            "risk_warnings": plan_obj.risk_warnings,
        },
    }