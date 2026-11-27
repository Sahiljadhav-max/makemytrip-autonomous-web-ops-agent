
from agents.browser_execution.browser_tools import BrowserTools
from agents.browser_execution.ai_browser_decision import (
    decide_next_browser_action,
)


def main():
    url = "http://localhost:8000/v1/offers.html"

    with BrowserTools() as browser:
        navigation = browser.navigate(url)

        if not navigation["ok"]:
            print("Navigation failed:", navigation)
            return

        observation = browser.inspect_page()

        if not observation["ok"]:
            print("Inspection failed:", observation)
            return

        print("Page:", observation["title"])
        print("URL:", observation["url"])
        print("Visible text length:", len(observation["visible_text"]))

        result = decide_next_browser_action(
            objective="Monitor competitor travel offers and discounts",
            observation=observation,
        )

        if not result["ok"]:
            print("AI decision failed:", result)
            return

        print("\nDeepSeek decision:")
        print("Action:", result["decision"]["action"])
        print("Reason:", result["decision"]["reason"])


if __name__ == "__main__":
    main()
