
"""Manual end-to-end test using real DeepSeek API calls."""

from agents.ai_operations_pipeline import run_ai_operations


def main():
    print("Starting real AI operations test...")

    result = run_ai_operations(
        workflow_name="offers",
        objective=(
            "Navigate to the offers page and collect "
            "available travel offers and discounts."
        ),
        url="http://localhost:8000/v1/offers.html",
    )

    print("Status:", result.get("status"))
    print("Records:", result.get("record_count", 0))
    print("Changes:", len(result.get("changes", [])))

    if result.get("history"):
        print("\nBrowser actions:")
        for step in result["history"]:
            print(
                "Action:", step.get("action"),
                "| Reason:", step.get("reason", ""),
            )

    if result.get("reasoning"):
        print("\nAI Reasoning:")
        print(result["reasoning"])

    if result.get("report"):
        print("\nAI Report:")
        print(result["report"])

    if not result.get("ok"):
        print("\nError:", result.get("error"))
        raise SystemExit(1)

    if result.get("status") == "baseline_required":
        print("No baseline available. Test stopped safely.")
        return

    if result.get("status") == "rerun_required":
        print("AI requested a rerun.")
        return

    if result.get("status") == "pending_review":
        print("Human review required.")

    print("\nREAL AI OPERATIONS TEST FINISHED")


if __name__ == "__main__":
    main()
