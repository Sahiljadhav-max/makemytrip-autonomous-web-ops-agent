from typing import Literal
from pydantic import BaseModel, Field

from agents.llm.deepseek_client import call_deepseek_structured
from extraction.schemas.contract import NEEDS_REVIEW_BELOW


class AIReasoningOutput(BaseModel):
    is_task_complete: bool
    needs_rerun: bool = False
    rerun_reason: str | None = None
    has_material_change: bool
    change_category: Literal[
        "price_drop",
        "price_hike",
        "discount_increase",
        "discount_decrease",
        "new_offer",
        "offer_removed",
        "validity_change",
        "availability_change",
        "copy_change",
        "partner_update",
        "multiple_changes",
        "no_change",
        "extraction_error",
    ]
    confidence_score: float = Field(ge=0.0, le=1.0)
    requires_human_review: bool
    review_reason: str | None = None
    reasoning_trace: str


class AICompletionOutput(BaseModel):
    executive_summary: str
    what_changed: list[str]
    business_impact: str
    recommended_owner_team: Literal[
        "Growth / Marketing",
        "Revenue Management",
        "Partner Operations",
        "Engineering / QA",
    ]
    recommended_actions: list[str]
    source_citations: list[str]
    uncertainty_notes: str | None = None


def evaluate_reasoning(
    workflow: str,
    url: str,
    current_records: list[dict],
    previous_records: list[dict],
    detected_changes: list[dict],
) -> dict:
    """Run DeepSeek reasoning over extracted records, prior snapshots, and diffs."""
    system_prompt = (
        "You are the MakeMyTrip Operations Reasoning & Change-Detection Agent. "
        "Analyze current_records, previous_records, and detected_changes. "
        "Use only the supplied evidence. Never invent prices, discounts, "
        "booking trends, or business outcomes.\n"

        "Rules:\n"
        "1. Distinguish meaningful business changes from formatting noise.\n"

        "2. IMPORTANT: A discount decreasing from 25% to 15% means "
        "the discount became smaller. It is NOT a price drop. "
        "A smaller discount may increase the effective customer price, "
        "but do not claim an actual price change without price data.\n"

        "3. Use price_drop and price_hike only when actual hotel "
        "or product price values decrease or increase.\n"

        "4. For offers, explain discount increases or decreases "
        "accurately in reasoning_trace. Do not classify a discount "
        "reduction as price_drop.\n"

        "5. Set needs_rerun=true ONLY if critical fields appear "
        "incomplete because of a transient page-loading issue.\n"

        f"6. Set requires_human_review=true if confidence_score "
        f"< {NEEDS_REVIEW_BELOW}, or any item has missing_data, "
        "or any extracted record has confidence below the threshold.\n"

        "7. confidence_score represents confidence in the overall "
        "reasoning, not the confidence of every extracted record. "
        "Explain low-confidence individual records separately.\n"

        "8. Explain your logic concisely in reasoning_trace."
        
        "9. If detected_changes contain multiple distinct types of "
        "business changes, set change_category='multiple_changes'. "
        "Use discount_increase or discount_decrease when that is "
        "the primary change type. Never classify discount changes "
        "as price changes without actual price evidence.\n"
)

    user_payload = {
        "workflow": workflow,
        "source_url": url,
        "confidence_threshold": NEEDS_REVIEW_BELOW,
        "current_records": current_records,
        "previous_records": previous_records,
        "detected_changes": detected_changes,
    }

    res = call_deepseek_structured(system_prompt, user_payload, AIReasoningOutput)
    if not res["ok"]:
        return res

    reasoning: AIReasoningOutput = res["data"]
    return {"ok": True, "reasoning": reasoning.model_dump()}


def generate_completion_summary(
    workflow: str,
    url: str,
    reasoning_data: dict,
    detected_changes: list[dict],
) -> dict:
    """Generate final executive report + exact pipeline status ('completed' or 'pending_review')."""
    system_prompt = (
        "You are the MakeMyTrip Operations Completion Agent. "
        "Synthesize verified changes and reasoning output into a clear, actionable operational report. "
        "Rules:\n"
        "1. Summarize what changed and its commercial impact for MakeMyTrip.\n"
        "2. Always cite the exact source_url in source_citations.\n"
        "3. Include uncertainty_notes if requires_human_review is true.\n"
        "4. Route follow-up to the right team: 'Growth / Marketing', 'Revenue Management', "
        "'Partner Operations', or 'Engineering / QA'."
    )

    user_payload = {
        "workflow": workflow,
        "source_url": url,
        "reasoning": reasoning_data,
        "detected_changes": detected_changes,
    }

    res = call_deepseek_structured(system_prompt, user_payload, AICompletionOutput)
    if not res["ok"]:
        return res

    comp: AICompletionOutput = res["data"]

    # Format a clean human-readable report string for agents/run.py & FastAPI RunOut.summary
    lines = [
        f"AI Operations Report ({workflow.upper()})",
        f"Owner Team: {comp.recommended_owner_team}",
        f"Summary: {comp.executive_summary}",
        "",
        "What Changed:",
    ]
    if comp.what_changed:
        lines.extend(f"- {item}" for item in comp.what_changed)
    else:
        lines.append("- No material changes detected.")

    lines.extend(["", f"Business Impact: {comp.business_impact}"])

    if comp.recommended_actions:
        lines.append("\nRecommended Actions:")
        lines.extend(f"- {act}" for act in comp.recommended_actions)

    if comp.uncertainty_notes:
        lines.append(f"\nHuman Review Note: {comp.uncertainty_notes}")

    lines.append(f"\nSources: {', '.join(comp.source_citations)}")

    status = "pending_review" if reasoning_data.get("requires_human_review") else "completed"

    return {
        "ok": True,
        "completion": comp.model_dump(),
        "report_text": "\n".join(lines),
        "status": status,
    }