
from agents.browser_execution.browser_tools import BrowserTools

#test that the browser can navigate to a local test page and inspect its content
def test_browser_navigation_and_inspection():
    url = "http://localhost:8000/v1/offers.html"

    with BrowserTools() as browser:
        navigation = browser.navigate(url)

        assert navigation["ok"] is True, navigation
        assert navigation["url"] == url

        observation = browser.inspect_page()

        assert observation["ok"] is True, observation
        assert observation["url"] == url
        assert isinstance(observation["visible_text"], str)
        assert observation["visible_text"].strip()
        assert len(observation["visible_text"]) <= 4000

# test that the browser blocks navigation to unapproved domains and local services
def test_browser_blocks_unapproved_navigation():
    with BrowserTools() as browser:
        result = browser.navigate(
            "http://localhost:8001/docs"
        )

        assert result["ok"] is False
        assert "Unapproved local service" in result["error"]


def test_browser_blocks_external_domain():
    with BrowserTools() as browser:
        result = browser.navigate(
            "https://example.com"
        )

        assert result["ok"] is False
        assert "allowlisted" in result["error"].lower()

# test redirect safety check

def test_browser_blocks_external_redirect():
    with BrowserTools() as browser:
        browser.page.route(
            "**/redirect-test",
            lambda route: route.fulfill(
                status=302,
                headers={
                    "Location": "https://example.com"
                },
                body=""
            )
        )

        result = browser.navigate(
            "http://localhost:8000/redirect-test"
        )

        assert result["ok"] is False


def test_discover_clickable_elements():
    from agents.browser_execution.browser_tools import BrowserTools

    with BrowserTools() as browser:
        navigation = browser.navigate(
            "http://localhost:8000/v1/offers.html"
        )

        assert navigation["ok"] is True

        result = browser.discover_clickable_elements()

        assert result["ok"] is True
        assert isinstance(result["elements"], list)
        assert result["count"] == len(result["elements"])
        assert result["count"] <= 20

        for element in result["elements"]:
            assert element["id"].startswith("element_")
            assert element["tag"] in {"button", "a", "input"}
            assert isinstance(element["text"], str)
            assert element["text"].strip()


def test_discover_actual_buttons():
    from agents.browser_execution.browser_tools import BrowserTools

    with BrowserTools() as browser:
        navigation = browser.navigate(
            "http://localhost:8000/v1/offers.html"
        )

        assert navigation["ok"] is True

        # Add controlled test elements to the mock page.
        browser.page.locator("body").evaluate("""
            (body) => {
                const button = document.createElement("button");
                button.textContent = "Accept Cookies";
                body.appendChild(button);

                const link = document.createElement("a");
                link.href = "/v1/hotels.html";
                link.textContent = "View Hotels";
                body.appendChild(link);
            }
        """)

        result = browser.discover_clickable_elements()

        assert result["ok"] is True

        texts = [element["text"] for element in result["elements"]]

        assert "Accept Cookies" in texts
        assert "View Hotels" in texts

        ids = [element["id"] for element in result["elements"]]

        assert len(ids) == len(set(ids))


def test_click_target_identity_verification():
    from agents.browser_execution.browser_tools import BrowserTools

    with BrowserTools() as browser:
        navigation = browser.navigate(
            "http://localhost:8000/v1/offers.html"
        )

        assert navigation["ok"] is True

        # Add a test button to the page.
        browser.page.locator("body").evaluate("""
            (body) => {
                const button = document.createElement("button");
                button.id = "identity-test-button";
                button.textContent = "View Offers";
                body.appendChild(button);
            }
        """)

        # Discover clickable elements.
        result = browser.discover_clickable_elements()

        assert result["ok"] is True

        target_id = next(
            element["id"]
            for element in result["elements"]
            if element["text"] == "View Offers"
        )

        # Original button should be valid.
        verified = browser.verify_click_target(target_id)

        assert verified["ok"] is True

        # Change the button's text.
        browser.page.locator(
            "#identity-test-button"
        ).evaluate(
            "(button) => button.textContent = 'Delete Account'"
        )

        # Modified button should be rejected.
        rejected = browser.verify_click_target(target_id)

        assert rejected["ok"] is False
        assert rejected["error"] == "Target identity has changed"


def test_safe_click_allows_approved_link():
    from agents.browser_execution.browser_tools import BrowserTools

    with BrowserTools() as browser:
        assert browser.navigate(
            "http://localhost:8000/v1/offers.html"
        )["ok"]

        browser.page.locator("body").evaluate("""
            (body) => {
                const link = document.createElement("a");
                link.href = "/v1/offers.html";
                link.textContent = "Open Offers";
                body.appendChild(link);
            }
        """)

        result = browser.discover_clickable_elements()

        target_id = next(
            item["id"]
            for item in result["elements"]
            if item["text"] == "Open Offers"
        )

        clicked = browser.click_target(target_id)
        print("\nCLICK RESULT:", clicked)

        assert clicked["ok"] is True
        assert clicked["url"].endswith("/v1/offers.html")
        assert browser.approved_targets == {}


def test_safe_click_blocks_external_link():
    from agents.browser_execution.browser_tools import BrowserTools

    with BrowserTools() as browser:
        assert browser.navigate(
            "http://localhost:8000/v1/offers.html"
        )["ok"]

        browser.page.locator("body").evaluate("""
            (body) => {
                const link = document.createElement("a");
                link.href = "https://example.com";
                link.textContent = "External Site";
                body.appendChild(link);
            }
        """)

        result = browser.discover_clickable_elements()

        target_id = next(
            item["id"]
            for item in result["elements"]
            if item["text"] == "External Site"
        )

        clicked = browser.click_target(target_id)

        assert clicked["ok"] is False


def test_browser_rejects_cookie_consent():
    from agents.browser_execution.browser_tools import BrowserTools

    with BrowserTools() as browser:
        result = browser.navigate(
            "http://localhost:8000/v1/offers.html"
        )

        assert result["ok"] is True

        overlay = browser.page.locator(
            "#cookie-consent-overlay"
        )

        assert overlay.is_visible()

        consent = browser.handle_cookie_consent("reject")

        assert consent["ok"] is True
        assert consent["choice"] == "reject"
        assert overlay.count() == 0

        # Consent remains dismissed after navigation.
        browser.navigate(
            "http://localhost:8000/v1/hotels.html"
        )

        assert browser.page.locator(
            "#cookie-consent-overlay"
        ).count() == 0
