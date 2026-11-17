import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # repo root


def save_page(version, filename, title, cards):
    page = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>SkyNest Holidays - {title}</title></head>
<body>
  <h1>SkyNest Holidays: {title}</h1>{cards}
</body>
</html>"""
    os.makedirs(ROOT / "mock_site" / version, exist_ok=True)
    with open(ROOT / "mock_site" / version / filename, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"Created mock_site/{version}/{filename}")


def build_offers(version):
    with open(ROOT / "data" / f"offers_{version}.json", encoding="utf-8") as f:
        offers = json.load(f)
    cards = ""
    for offer in offers:
        cards += f"""
  <div class="offer-card" style="border:1px solid #ccc; padding:10px; margin:10px 0">
    <h3 class="offer-name">{offer['name']}</h3>
    <p class="discount">{offer['discount']}</p>
    <span class="valid">Valid till {offer['valid']}</span>
  </div>"""
    save_page(version, "offers.html", "Current Offers", cards)


def build_hotels(version):
    with open(ROOT / "data" / f"hotels_{version}.json", encoding="utf-8") as f:
        hotels = json.load(f)
    cards = ""
    for h in hotels:
        cards += f"""
  <div class="hotel-card" style="border:1px solid #ccc; padding:10px; margin:10px 0">
    <h3 class="hotel-name">{h['name']}</h3>
    <span class="city">{h['city']}</span>
    <p class="room">{h['room']}</p>
    <p class="price">{h['price']}</p>
    <span class="availability">{h['availability']}</span>
  </div>"""
    save_page(version, "hotels.html", "Hotel Rates", cards)

def build_campaigns(version):
    with open(ROOT / "data" / f"campaigns_{version}.json", encoding="utf-8") as f:
        campaigns = json.load(f)
    cards = ""
    for c in campaigns:
        cards += f"""
  <div class="campaign-card" style="border:1px solid #ccc; padding:10px; margin:10px 0">
    <span class="placement">{c['placement']}</span>
    <h3 class="headline">{c['headline']}</h3>
    <p class="offer-text">{c['offer']}</p>
    <a class="cta" href="/offers/{c['slug']}">{c['cta']}</a>
    <span class="valid">{c['valid']}</span>
  </div>"""
    save_page(version, "campaigns.html", "Campaigns", cards)

if __name__ == "__main__":
    for version in ["v1", "v2"]:
        build_offers(version)
        build_hotels(version)
        build_campaigns(version)