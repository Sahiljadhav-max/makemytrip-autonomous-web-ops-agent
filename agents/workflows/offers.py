from extraction.parsers.extract import extract_offers
from agents.reasoning_loop.compare import compare as compare_offers
from agents.completion.summary import build_summary

NAME = "offers"
OWNER = "Growth / Marketing"


def extract(html, url):
    """Read the page and return a list of records."""
    return extract_offers(html, url)


def compare(old, new):
    """Compare two lists of records and return the list of changes."""
    return compare_offers(old, new)


def summarize(changes):
    """Turn the changes into a report. Return (report_text, status)."""
    return build_summary(changes)