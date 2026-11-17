import re
from datetime import datetime
from bs4 import BeautifulSoup
from extraction.normalizers.cleaning import parse_discount, parse_date
from extraction.parsers.extract import read, card_snippet


def clean_text(text):
    """Lowercase and collapse extra spaces, so 'BOOK NOW' and 'Book now' compare as equal."""
    return re.sub(r"\s+", " ", text).strip().lower()


def extract_campaigns(html, source_url):
    soup = BeautifulSoup(html, "html.parser")
    timestamp = datetime.now().isoformat(timespec="seconds")
    records = []

    for card in soup.select(".campaign-card"):
        headline = read(card, ".headline")
        offer_text = read(card, ".offer-text")
        cta = read(card, ".cta")
        placement = read(card, ".placement")
        valid_text = read(card, ".valid")

        # The button's link stays the same even when the wording changes, so it is our matching key
        link = card.select_one(".cta")
        href = link.get("href", "") if link else ""
        slug = href.rstrip("/").split("/")[-1]

        # Only treat a number as a discount if the text says "off" (otherwise it may be a price)
        if "off" in offer_text.lower():
            discount_type, discount_value = parse_discount(offer_text)
        else:
            discount_type, discount_value = None, None

        valid_till = parse_date(valid_text)

        confidence, notes = 0.95, []
        if not slug:
            confidence = 0.3
            notes.append("campaign link missing, cannot match across runs")
        if not headline:
            confidence = min(confidence, 0.3)
            notes.append("headline missing")
        if valid_till is None:
            confidence = min(confidence, 0.6)
            notes.append("no end date stated")

        records.append({
            "key": slug or clean_text(headline),
            "slug": slug,
            "headline": headline, "headline_norm": clean_text(headline),
            "offer_text": offer_text, "offer_norm": clean_text(offer_text),
            "cta": cta, "cta_norm": clean_text(cta),
            "placement": placement, "placement_norm": clean_text(placement),
            "discount_type": discount_type, "discount_value": discount_value,
            "valid_text": valid_text, "valid_till": valid_till,
            "source_url": source_url, "timestamp": timestamp,
            "confidence": confidence, "notes": notes,
            "snippet": card_snippet(card),
        })

    return records