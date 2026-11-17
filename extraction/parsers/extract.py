from datetime import datetime
from bs4 import BeautifulSoup
from extraction.normalizers.cleaning import parse_discount, parse_date


def read(card, selector):
    """Return the text of one labeled piece inside a card, or '' if it isn't there."""
    tag = card.select_one(selector)
    return tag.get_text(strip=True) if tag else ""


def card_snippet(card):
    """The visible text of the whole card with spaces tidied. Kept as evidence for reviewers."""
    return " ".join(card.get_text(" ", strip=True).split())


def extract_offers(html, source_url):
    soup = BeautifulSoup(html, "html.parser")
    timestamp = datetime.now().isoformat(timespec="seconds")
    records = []

    for card in soup.select(".offer-card"):
        name = read(card, ".offer-name")
        discount_text = read(card, ".discount")
        valid_text = read(card, ".valid")

        discount_type, discount_value = parse_discount(discount_text)
        valid_till = parse_date(valid_text)

        confidence = 0.95
        notes = []
        if discount_value is None:
            confidence = 0.4
            notes.append("discount has no number")
        if valid_till is None:
            confidence = min(confidence, 0.6)
            notes.append("date missing or unreadable")

        records.append({
            "name": name,
            "discount_text": discount_text,
            "discount_type": discount_type,
            "discount_value": discount_value,
            "valid_till": valid_till,
            "source_url": source_url,
            "timestamp": timestamp,
            "confidence": confidence,
            "notes": notes,
            "snippet": card_snippet(card),
        })

    return records