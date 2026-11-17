import re
from datetime import datetime


def parse_discount(text):
    """Turn discount text into (type, number). Return (None, None) if there is no number."""
    # Case 1: a percentage, like "Up to 15% off"
    match = re.search(r"(\d+)\s*%", text)
    if match:
        return "percent", float(match.group(1))

    # Case 2: a flat money amount, like "Flat Rs 2,000 off"
    match = re.search(r"Rs\s*([\d,]+)", text)
    if match:
        return "flat", float(match.group(1).replace(",", ""))

    # Case 3: no number at all, like "Special price, see details"
    return None, None


def parse_date(text):
    """Turn 'Valid till 31 Dec 2026' into '2026-12-31'. Return None if it can't be read."""
    text = text.replace("Valid till", "").strip()
    for fmt in ("%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            pass
    return None 

def parse_price(text):
    """Turn 'Rs 6,500 per night' into 6500.0. Return None if there is no price."""
    match = re.search(r"Rs\.?\s*([\d,]+)", text)
    if match:
        return float(match.group(1).replace(",", ""))
    return None


# This block only runs when we run THIS file directly (a quick self-test)
if __name__ == "__main__":
    for t in ["Up to 15% off", "10% off", "Flat Rs 2,000 off", "Special price, see details"]:
        print(t, "->", parse_discount(t))

    for d in ["Valid till 31 Dec 2026", "Valid till 10 Dec 2026", "Valid till 99 Foo 2026"]:
        print(d, "->", parse_date(d))
