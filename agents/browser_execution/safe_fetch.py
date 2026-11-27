import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

from agents import config

TIMEOUT_MS = 15000


def first_blocked_host(urls, allowed):
    """Return the first host in `urls` that is NOT allowed, or None if all are fine.
    (Pure function, so it can be tested without a browser.)"""
    for url in urls:
        host = (urlparse(url).hostname or "").lower()
        if host not in allowed:
            return host or "(no host)"
    return None


def redirect_chain(response, final_url):
    """Every URL the browser passed through: the final page plus each redirect before it."""
    urls = [final_url]
    request = response.request if response is not None else None
    while request is not None and request.redirected_from is not None:
        request = request.redirected_from
        urls.append(request.url)
    return urls


def safe_fetch(url, run_id):
    """Open a page safely. Return {'ok': True, 'html': ...} or
    {'ok': False, 'error_type': ..., 'detail': ...}."""
    allowed = config.allowed_domains()

    # Rule 1: only visit approved sites (checked BEFORE any browser starts)
    blocked = first_blocked_host([url], allowed)
    if blocked:
        return {"ok": False, "error_type": "policy_restriction",
                "detail": f"'{blocked}' is not on the allowlist"}

    # Rule 2: be polite, wait before visiting
    time.sleep(config.rate_limit_seconds())

    # Rule 3: never crash, always explain
    evidence = config.evidence_dir()
    evidence.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page()

                def guard_request(route):
                    request_url = route.request.url
                    parsed = urlparse(request_url)
                    host = (parsed.hostname or "").lower()

                    if parsed.scheme not in ("http", "https") or host not in allowed:
                        route.abort()
                        return

                    route.continue_()

                page.route("**/*", guard_request)

                response = page.goto(url, timeout=TIMEOUT_MS)
                if response is None or response.status >= 400:
                    status = response.status if response else "no response"
                    return {"ok": False, "error_type": "source_unavailable",
                            "detail": f"page returned status {status}"}

                # Rule 1b: an allowed page must not bounce us to a site that is not allowed
                blocked = first_blocked_host(redirect_chain(response, page.url), allowed)
                if blocked:
                    return {"ok": False, "error_type": "policy_restriction",
                            "detail": f"redirected to '{blocked}', which is not on the allowlist"}

                html = page.content()
                page.screenshot(path=str(evidence / f"{run_id}.png"), full_page=True)
            finally:
                browser.close()
    except Exception as e:
        return {"ok": False, "error_type": "source_unavailable",
                "detail": str(e).splitlines()[0]}

    # Rule 4: keep evidence of what we saw
    (evidence / f"{run_id}.html").write_text(html, encoding="utf-8")
    return {"ok": True, "html": html}
