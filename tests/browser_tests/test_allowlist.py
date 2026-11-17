"""Browser-safety tests. None of these start a real browser."""
from agents.browser_execution.safe_fetch import first_blocked_host, redirect_chain, safe_fetch


def test_allowed_host_passes():
    assert first_blocked_host(["http://localhost:8000/v1/offers.html"], {"localhost"}) is None


def test_unknown_host_is_blocked():
    assert first_blocked_host(["https://example.com/page"], {"localhost"}) == "example.com"


def test_one_bad_hop_in_a_redirect_chain_blocks_everything():
    chain = ["http://localhost/final", "https://evil.example/hop", "http://localhost/start"]
    assert first_blocked_host(chain, {"localhost"}) == "evil.example"


def test_url_without_a_host_is_blocked():
    assert first_blocked_host(["not a url"], {"localhost"}) == "(no host)"


def test_safe_fetch_refuses_a_non_allowlisted_site_before_opening_a_browser():
    out = safe_fetch("https://www.makemytrip.com/hotels", "t1")
    assert out["ok"] is False
    assert out["error_type"] == "policy_restriction"
    assert "allowlist" in out["detail"]


def test_allowlist_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("ALLOWED_DOMAINS", "books.toscrape.com")
    assert safe_fetch("http://localhost:8000/v1/offers.html", "t2")["error_type"] == "policy_restriction"


class _Req:
    def __init__(self, url, redirected_from=None):
        self.url, self.redirected_from = url, redirected_from


class _Resp:
    def __init__(self, request):
        self.request = request


def test_redirect_chain_lists_every_hop():
    start = _Req("http://localhost/start")
    hop = _Req("https://evil.example/hop", redirected_from=start)
    final = _Req("http://localhost/final", redirected_from=hop)
    assert redirect_chain(_Resp(final), "http://localhost/final") == [
        "http://localhost/final", "https://evil.example/hop", "http://localhost/start"]
