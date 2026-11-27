from unittest.mock import patch
from agents.planner.ai_planner import GeneratedPlan, PlanStep, generate_ai_plan
from agents.llm.reasoning_completion import (
    AICompletionOutput,
    AIReasoningOutput,
    evaluate_reasoning,
    generate_completion_summary,
)


def test_ai_pipeline_end_to_end():
    mock_plan = GeneratedPlan(
        objective_summary="Check competitor offers on localhost",
        steps=[
            PlanStep(
                step_number=1,
                action="open_page",
                workflow="offers",
                url="http://localhost:8000/v1/offers.html",
                description="Fetch competitor offers page",
            )
        ],
        extraction_schema={"name": "str", "discount_text": "str"},
        requires_approval=False,
        risk_warnings=[],
    )

    mock_reasoning = AIReasoningOutput(
        is_task_complete=True,
        needs_rerun=False,
        has_material_change=True,
        change_category="new_offer",
        confidence_score=0.92,
        requires_human_review=False,
        reasoning_trace="New 25% Goa discount detected with high confidence.",
    )

    mock_completion = AICompletionOutput(
        executive_summary="Competitor launched a 25% Goa Monsoon Sale.",
        what_changed=["New offer: Goa Monsoon Sale (25% off)"],
        business_impact="May impact MakeMyTrip weekend Goa bookings.",
        recommended_owner_team="Growth / Marketing",
        recommended_actions=["Review Goa hotel promo codes"],
        source_citations=["http://localhost:8000/v1/offers.html"],
    )

    with patch("agents.planner.ai_planner.call_deepseek_structured") as m_plan:
        m_plan.return_value = {"ok": True, "data": mock_plan, "raw": mock_plan.model_dump()}
        plan_res = generate_ai_plan("Monitor offers", ["localhost"])
        assert plan_res["ok"] is True
        assert plan_res["plan"]["steps"][0]["workflow"] == "offers"

    with patch("agents.llm.reasoning_completion.call_deepseek_structured") as m_reason:
        m_reason.return_value = {"ok": True, "data": mock_reasoning, "raw": mock_reasoning.model_dump()}
        reason_res = evaluate_reasoning("offers", "http://localhost:8000/v1/offers.html", [], [], [])
        assert reason_res["ok"] is True

        m_reason.return_value = {"ok": True, "data": mock_completion, "raw": mock_completion.model_dump()}
        comp_res = generate_completion_summary(
            "offers", "http://localhost:8000/v1/offers.html", reason_res["reasoning"], []
        )
        assert comp_res["ok"] is True
        assert comp_res["status"] == "completed"