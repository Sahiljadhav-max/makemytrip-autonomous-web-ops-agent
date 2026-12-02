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
        "You are the MakeMyTrip Autonomous Web Operations Planner Agent.\n"
        "Create a safe browser navigation plan for the user's monitoring objective.\n\n"

        "STRICT RULES:\n"
        "1. Choose the appropriate workflow: offers, hotels, or campaigns.\n"
        "2. The url_hint is the ONLY verified starting URL.\n"
        "3. NEVER invent website URLs, routes, endpoints, or hotel IDs.\n"
        "4. Use url_hint as the URL for every planned step.\n"
        "5. Describe navigation using browser actions, not guessed URLs.\n"
        "6. The browser execution agent must inspect the actual page and "
        "discover navigation links before clicking them.\n"
        "7. For hotels, navigate to Hotels using the website's actual interface.\n"
        "8. For offers, navigate to Offers using the website's actual interface.\n"
        "9. For campaigns, navigate to Campaigns using the website's actual interface.\n"
        "10. Handle cookie consent when encountered.\n"
        "11. Only use publicly accessible monitoring pages; do not attempt authentication or CAPTCHA.\n"
        "12. Extract only information actually observed on the website.\n"
        "13. Include the expected fields in extraction_schema.\n"
        "14. Set requires_approval=true for sensitive or high-impact operations.\n"
        "15. Every step must include step_number, action, workflow, url, and description.\n\n"

        "IMPORTANT:\n"
        "Planning does not mean the website has already been inspected. "
        "Do not claim that navigation or extraction has occurred. "
        "The browser agent will perform those actions during execution."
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