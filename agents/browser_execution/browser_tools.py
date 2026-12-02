from urllib.parse import urlparse, urljoin

from playwright.sync_api import sync_playwright

from agents.browser_execution.action_validator import validate_action
from agents import config
from agents.browser_execution.auth_session import restore_session


TIMEOUT_MS = 15000
MAX_OBSERVATION_CHARS = 4000
MAX_CLICKABLE_ELEMENTS = 20


class BrowserTools:
    """Controlled Playwright browser for approved mock websites."""

    def __init__(self):
        self.playwright = None
        self.browser = None
        self.page = None
        self.approved_targets = {}

    def __enter__(self):
        self.playwright = sync_playwright().start()

        try:
            self.browser = self.playwright.chromium.launch(headless=False)
            self.page = self.browser.new_page(
                accept_downloads=False
            )
            self.page.route("**/*", self._guard_request)
            return self

        except Exception:
            self.close()
            raise

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        self.approved_targets.clear()

        if self.browser is not None:
            self.browser.close()
            self.browser = None

        if self.playwright is not None:
            self.playwright.stop()
            self.playwright = None

        self.page = None

    def _guard_request(self, route):
        """Allow only approved mock-site HTTP requests."""

        parsed = urlparse(route.request.url)

        allowed = (
            parsed.scheme == "http"
            and parsed.hostname in {"localhost", "127.0.0.1"}
            and parsed.port == 8000
            and parsed.hostname in config.allowed_domains()
            and route.request.method in {"GET", "POST"}
        )

        if allowed:
            route.continue_()
        else:
            route.abort()

    def restore_auth(self, url):
        """Restore cookies/local storage into a new context before navigation."""
        from agents.browser_execution.auth_session import state_path
        path = state_path(url)
        if not path.is_file():
            return False
        try:
            # Storage state must be loaded when creating a context.
            old = self.page.context
            context = self.browser.new_context(storage_state=str(path), accept_downloads=False)
            page = context.new_page()
            page.route("**/*", self._guard_request)
            self.page = page
            old.close()
            return True
        except Exception:
            return False

    def navigate(self, url):
        """Navigate only to an approved mock website."""

        self.approved_targets.clear()

        validation = validate_action({
            "action": "navigate",
            "url": url,
        })

        if not validation["valid"]:
            return {
                "ok": False,
                "error": validation["reason"],
            }

        if self.page is None:
            return {
                "ok": False,
                "error": "Browser session is not started",
            }

        try:
            response = self.page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=TIMEOUT_MS,
            )

            final_check = validate_action({
                "action": "navigate",
                "url": self.page.url,
            })

            if not final_check["valid"]:
                return {
                    "ok": False,
                    "error": "Navigation ended at an unapproved URL",
                }

            if response is None or response.status >= 400:
                return {
                    "ok": False,
                    "error": "Page did not return a successful response",
                }

            return {
                "ok": True,
                "url": self.page.url,
                "title": self.page.title(),
            }

        except Exception as exc:
            return {
                "ok": False,
                "error": type(exc).__name__,
            }

    def inspect_page(self):
        """Return a limited observation of visible page text."""

        if self.page is None:
            return {
                "ok": False,
                "error": "Browser session is not started",
            }

        try:
            text = self.page.locator("body").inner_text(
                timeout=TIMEOUT_MS
            )

            return {
                "ok": True,
                "url": self.page.url,
                "title": self.page.title(),
                "visible_text": text[:MAX_OBSERVATION_CHARS],
                "truncated": len(text) > MAX_OBSERVATION_CHARS,
            }

        except Exception as exc:
            return {
                "ok": False,
                "error": type(exc).__name__,
            }
    def get_page_html(self):
        """Return the HTML of the current approved page."""

        if self.page is None:
            return {
                "ok": False,
                "error": "Browser session is not started",
            }

        validation = validate_action({
            "action": "navigate",
            "url": self.page.url,
        })

        if not validation["valid"]:
            return {
                "ok": False,
                "error": validation["reason"],
            }

        try:
            return {
                "ok": True,
                "url": self.page.url,
                "html": self.page.content(),
            }

        except Exception as exc:
            return {
                "ok": False,
                "error": type(exc).__name__,
            }
    def discover_clickable_elements(self):
        """Discover visible clickable elements."""

        if self.page is None:
            return {
                "ok": False,
                "error": "Browser session is not started",
            }

        self.approved_targets.clear()

        try:
            elements = self.page.locator(
                "button, a[href], input[type='button']"
            )

            discovered = []

            for index in range(
                min(elements.count(), MAX_CLICKABLE_ELEMENTS)
            ):
                element = elements.nth(index)

                if not element.is_visible():
                    continue

                if not element.is_enabled():
                    continue

                tag = element.evaluate(
                    "(el) => el.tagName.toLowerCase()"
                )

                text = element.inner_text().strip()

                if not text:
                    text = element.get_attribute("aria-label") or ""

                if not text:
                    text = element.get_attribute("value") or ""

                if not text:
                    continue

                element_id = f"element_{index}"

                self.approved_targets[element_id] = {
                    "element": element.element_handle(),
                    "tag": tag,
                    "text": text[:100],
                    "url": self.page.url,
                }

                discovered.append({
                    "id": element_id,
                    "tag": tag,
                    "text": text[:100],
                })

            return {
                "ok": True,
                "elements": discovered,
                "count": len(discovered),
            }

        except Exception as exc:
            self.approved_targets.clear()
            return {
                "ok": False,
                "error": type(exc).__name__,
            }

    def verify_click_target(self, target_id):
        """Check whether a discovered element still matches."""

        target = self.approved_targets.get(target_id)

        if target is None or self.page is None:
            return {
                "ok": False,
                "error": "Target is not registered",
            }

        try:
            element = target["element"]

            if not element.is_visible() or not element.is_enabled():
                return {
                    "ok": False,
                    "error": "Target is no longer available",
                }

            current_tag = element.evaluate(
                "(el) => el.tagName.toLowerCase()"
            )

            current_text = element.inner_text().strip()

            if not current_text:
                current_text = (
                    element.get_attribute("aria-label")
                    or element.get_attribute("value")
                    or ""
                )

            if (
                current_tag != target["tag"]
                or current_text[:100] != target["text"]
                or self.page.url != target["url"]
            ):
                return {
                    "ok": False,
                    "error": "Target identity has changed",
                }

            return {
                "ok": True,
                "target": target_id,
            }

        except Exception:
            return {
                "ok": False,
                "error": "Target is detached or unavailable",
            }

    def click_target(self, target_id):
        """Click only approved, ordinary mock-site links."""

        validation = validate_action(
            {
                "action": "click",
                "target": target_id,
            },
            approved_targets=list(self.approved_targets.keys()),
        )

        if not validation["valid"]:
            print(
                "BROWSER CLICK REGISTRY MISMATCH:",
                "target=", repr(target_id),
                "registered=", list(self.approved_targets.keys()),
                "url=", self.page.url if self.page else None,
                flush=True,
            )
            return {
                "ok": False,
                "error": validation["reason"],
            }

        verification = self.verify_click_target(target_id)

        if not verification["ok"]:
            return verification

        target = self.approved_targets[target_id]
        element = target["element"]

        # JavaScript-driven buttons are not yet authorized.
        if target["tag"] != "a":
            return {
                "ok": False,
                "error": "Only ordinary links are currently clickable",
            }

        try:
            href = element.get_attribute("href")
            if not href:
                return {
                    "ok": False,
                    "error": "Link has no destination",
                }

            destination = urljoin(self.page.url, href)

            destination_check = validate_action({
                "action": "navigate",
                "url": destination,
            })

            if not destination_check["valid"]:
                return {
                    "ok": False,
                    "error": destination_check["reason"],
                }

            # Reject special link behavior and download links.
            unsafe = element.evaluate("""
                (el) => (
                    el.hasAttribute("download") ||
                    el.hasAttribute("onclick") ||
                    el.hasAttribute("ping") ||
                    el.target === "_blank" ||
                    el.closest("form") !== null
                )
            """)

            if unsafe:
                return {
                    "ok": False,
                    "error": "Link behavior is not approved",
                }

            # Navigate directly rather than running link click handlers.
            return self.navigate(destination)


        except Exception as exc:
            return {
                "ok": False,
                "error": type(exc).__name__,
            }


    def handle_cookie_consent(self, choice="reject"):
        """Handle only the approved mock-site cookie dialog."""

        if self.page is None:
            return {
                "ok": False,
                "error": "Browser session is not started",
            }

        if choice not in {"accept", "reject"}:
            return {
                "ok": False,
                "error": "Unsupported cookie preference",
            }

        # This capability is restricted to the local mock site.
        from urllib.parse import urlparse

        parsed = urlparse(self.page.url)

        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"localhost", "127.0.0.1"}
            or parsed.port != 8000
        ):
            return {
                "ok": False,
                "error": "Cookie handling is restricted to the mock site",
            }

        button_id = (
            "reject-cookies"
            if choice == "reject"
            else "accept-cookies"
        )

        try:
            dialog = self.page.locator(
                "#cookie-consent-overlay "
                ".cookie-consent-dialog[role='dialog']"
            )

            button = dialog.locator(f"button#{button_id}")

            if dialog.count() != 1 or button.count() != 1:
                return {
                    "ok": False,
                    "error": "Approved cookie dialog was not found",
                }

            if not dialog.is_visible() or not button.is_visible():
                return {
                    "ok": False,
                    "error": "Cookie dialog is not visible",
                }

            if not button.is_enabled():
                return {
                    "ok": False,
                    "error": "Cookie button is disabled",
                }

            button.click(timeout=5000)

            self.page.locator(
                "#cookie-consent-overlay"
            ).wait_for(state="detached", timeout=5000)

            return {
                "ok": True,
                "action": "cookie_consent",
                "choice": choice,
            }

        except Exception as exc:
            return {
                "ok": False,
                "error": type(exc).__name__,
            }