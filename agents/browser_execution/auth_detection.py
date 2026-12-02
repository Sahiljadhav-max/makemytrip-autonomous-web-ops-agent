"""Deterministic authentication-page classification for controlled mock sites."""
from urllib.parse import urlparse


def classify_auth_page(page):
    """Return PUBLIC, LOGIN, or SIGNUP; does not perform authentication."""
    marker = page.locator('[data-auth-page]').first
    if marker.count():
        value = (marker.get_attribute('data-auth-page') or '').strip().lower()
        if value in {'login', 'signin', 'sign-in'}:
            return 'LOGIN'
        if value in {'signup', 'register', 'sign-up'}:
            return 'SIGNUP'

    path = urlparse(page.url).path.lower().rstrip('/')
    password_fields = page.locator('input[type="password"]')
    if not password_fields.count():
        return 'PUBLIC'

    segment = path.rsplit('/', 1)[-1].removesuffix('.html')
    if segment in {'signup', 'sign-up', 'register', 'registration'}:
        return 'SIGNUP'
    if segment in {'login', 'signin', 'sign-in'}:
        return 'LOGIN'

    # Unknown password form: do not silently treat as a known login page.
    return 'UNKNOWN_AUTH'
