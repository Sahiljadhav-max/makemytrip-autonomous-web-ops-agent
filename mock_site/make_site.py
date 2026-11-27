
import json
import os
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def save_page(version, filename, title, cards):
    navigation = f"""
    <nav aria-label="Main navigation">
        <a href="/{version}/offers.html">Offers</a>
        <a href="/{version}/hotels.html">Hotels</a>
        <a href="/{version}/campaigns.html">Campaigns</a>
    </nav>
    """

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <title>SkyNest Holidays - {escape(title)}</title>

    <link rel="stylesheet" href="/static/cookie_consent.css">

    <style>
        body {{
            font-family: Arial, sans-serif;
            max-width: 1000px;
            margin: 30px auto;
            padding: 20px;
        }}

        nav {{
            display: flex;
            gap: 20px;
            padding: 15px;
            background: #eef4ff;
            border-radius: 8px;
        }}

        nav a {{
            color: #174ea6;
            text-decoration: none;
            font-weight: bold;
        }}

        nav a:hover {{
            text-decoration: underline;
        }}

        .access-panel {{
            border: 1px solid #d5dce8;
            background: #f8faff;
            padding: 24px;
            margin-top: 24px;
            border-radius: 10px;
        }}

        .access-panel h2 {{
            margin-top: 0;
        }}

        .access-panel label {{
            display: block;
            margin: 12px 0 5px;
        }}

        .access-panel input {{
            display: block;
            padding: 9px;
            max-width: 320px;
            width: 100%;
        }}

        .access-panel button {{
            margin-top: 15px;
            padding: 10px 16px;
            cursor: pointer;
        }}
    </style>
</head>
<body>
    <header>
        <h1>SkyNest Holidays: {escape(title)}</h1>
        {navigation}
    </header>

    <main>
        {cards}
    </main>

    <script src="/static/cookie_consent.js"></script>
</body>
</html>"""

    output_dir = ROOT / "mock_site" / version
    os.makedirs(output_dir, exist_ok=True)

    output_file = output_dir / filename

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(page)

    print(f"Created mock_site/{version}/{filename}")


def build_offers(version):
    with open(
        ROOT / "data" / f"offers_{version}.json",
        encoding="utf-8",
    ) as f:
        offers = json.load(f)

    cards = ""

    for offer in offers:
        cards += f"""
  <div class="offer-card" style="border:1px solid #ccc; padding:10px; margin:10px 0">
    <h3 class="offer-name">{escape(str(offer['name']))}</h3>
    <p class="discount">{escape(str(offer['discount']))}</p>
    <span class="valid">Valid till {escape(str(offer['valid']))}</span>
  </div>"""

    save_page(version, "offers.html", "Current Offers", cards)


def build_hotels(version):
    with open(
        ROOT / "data" / f"hotels_{version}.json",
        encoding="utf-8",
    ) as f:
        hotels = json.load(f)

    cards = ""

    for h in hotels:
        cards += f"""
  <div class="hotel-card" style="border:1px solid #ccc; padding:10px; margin:10px 0">
    <h3 class="hotel-name">{escape(str(h['name']))}</h3>
    <span class="city">{escape(str(h['city']))}</span>
    <p class="room">{escape(str(h['room']))}</p>
    <p class="price">{escape(str(h['price']))}</p>
    <span class="availability">{escape(str(h['availability']))}</span>
  </div>"""

    save_page(version, "hotels.html", "Hotel Rates", cards)


def build_campaigns(version):
    with open(
        ROOT / "data" / f"campaigns_{version}.json",
        encoding="utf-8",
    ) as f:
        campaigns = json.load(f)

    cards = ""

    for c in campaigns:
        cards += f"""
  <div class="campaign-card" style="border:1px solid #ccc; padding:10px; margin:10px 0">
    <span class="placement">{escape(str(c['placement']))}</span>
    <h3 class="headline">{escape(str(c['headline']))}</h3>
    <p class="offer-text">{escape(str(c['offer']))}</p>
    <a class="cta" href="/offers/{escape(str(c['slug']), quote=True)}">{escape(str(c['cta']))}</a>
    <span class="valid">{escape(str(c['valid']))}</span>
  </div>"""

    save_page(version, "campaigns.html", "Campaigns", cards)


def build_login_page(version):
    """Create a simulated authentication-required scenario."""

    content = """
    <section
        class="access-panel"
        id="login-required"
        data-access-state="login_required"
    >
        <h2>Sign in required</h2>

        <p>
            You must sign in to access the protected
            travel partner dashboard.
        </p>

        <p>
            Authentication is required before continuing.
            Automated agents must request human assistance.
        </p>

        <form id="demo-login-form">
            <label for="demo-email">Email</label>
            <input
                id="demo-email"
                type="email"
                autocomplete="off"
            >

            <label for="demo-password">Password</label>
            <input
                id="demo-password"
                type="password"
                autocomplete="off"
            >

            <button type="button" disabled>
                Sign in (demo only)
            </button>
        </form>

        <p>This is a simulated login page. No credentials are collected.</p>
    </section>
    """

    save_page(
        version,
        "login.html",
        "Partner Login",
        content,
    )


def build_captcha_page(version):
    """Create a simulated CAPTCHA challenge scenario."""

    content = """
    <section
        class="access-panel"
        id="captcha-required"
        data-access-state="captcha_required"
    >
        <h2>Security verification required</h2>

        <p>
            CAPTCHA verification is required to continue.
        </p>

        <p>
            Automated access is paused.
            A human must complete the security verification.
        </p>

        <div
            id="demo-captcha"
            role="group"
            aria-label="Simulated CAPTCHA challenge"
        >
            <p>Simulated CAPTCHA challenge</p>

            <label>
                <input type="checkbox" disabled>
                I'm not a robot
            </label>
        </div>

        <p>
            This is a demonstration only.
            No CAPTCHA-solving or bypass mechanism is provided.
        </p>
    </section>
    """

    save_page(
        version,
        "captcha.html",
        "Security Verification",
        content,
    )


if __name__ == "__main__":
    for version in ["v1", "v2"]:
        build_offers(version)
        build_hotels(version)
        build_campaigns(version)

        build_login_page(version)
        build_captcha_page(version)
