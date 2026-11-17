from datetime import datetime
from bs4 import BeautifulSoup
from extraction.normalizers.cleaning import parse_price
from extraction.parsers.extract import read, card_snippet


def extract_hotels(html, source_url):
    soup = BeautifulSoup(html, "html.parser")
    timestamp = datetime.now().isoformat(timespec="seconds")
    records = []

    for card in soup.select(".hotel-card"):
        name = read(card, ".hotel-name")
        city = read(card, ".city")
        room = read(card, ".room")
        price_text = read(card, ".price")
        availability_text = read(card, ".availability").lower()

        price = parse_price(price_text)

        if "sold" in availability_text:
            availability = "sold_out"
        elif "available" in availability_text:
            availability = "available"
        else:
            availability = "unknown"

        confidence = 0.95
        notes = []
        if price is None:
            confidence = 0.4
            notes.append("price not stated as a number")
        if availability == "unknown":
            confidence = min(confidence, 0.6)
            notes.append("availability not clear")

        records.append({
            "key": f"{name}|{room}".lower(),
            "name": name,
            "city": city,
            "room": room,
            "price_text": price_text,
            "price": price,
            "currency": "INR",
            "availability": availability,
            "source_url": source_url,
            "timestamp": timestamp,
            "confidence": confidence,
            "notes": notes,
            "snippet": card_snippet(card),
        })

    return records