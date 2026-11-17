from extraction.parsers.extract_hotels import extract_hotels
from agents.reasoning_loop.compare_hotels import compare_hotels
from agents.completion.summary_hotels import build_hotel_summary

NAME = "hotels"
OWNER = "Revenue / Operations"


def extract(html, url):
    """Read the page and return a list of records."""
    return extract_hotels(html, url)


def compare(old, new):
    """Compare two lists of records and return the list of changes."""
    return compare_hotels(old, new)


def summarize(changes):
    """Turn the changes into a report. Return (report_text, status)."""
    return build_hotel_summary(changes)