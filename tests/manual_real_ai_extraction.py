
from agents.browser_execution.ai_extraction_pipeline import (
    run_ai_extraction,
)


def main():
    print("Starting real DeepSeek extraction test...")

    result = run_ai_extraction(
        workflow_name="offers",
        objective=(
            "Navigate to the Offers page and collect "
            "the available travel offers and discounts."
        ),
        url="http://localhost:8000/v1/hotels.html",
    )

    print("Status:", result.get("status"))
    print("Final URL:", result.get("final_url"))
    print("Records extracted:", result.get("record_count", 0))

    for entry in result.get("history", []):
        print(
            "Step:",
            entry.get("step"),
            "| Action:",
            entry.get("action"),
            "| Reason:",
            entry.get("reason", ""),
        )

    if not result.get("ok"):
        print("Error:", result.get("error"))
        raise SystemExit(1)

    assert result["status"] == "completed"
    assert result["final_url"].endswith("/offers.html")
    assert result["record_count"] == 5

    print("\nREAL AI EXTRACTION TEST PASSED")


if __name__ == "__main__":
    main()
