from extraction.parsers.extract_campaigns import extract_campaigns
from agents.reasoning_loop.compare_campaigns import compare_campaigns
from agents.completion.summary_campaigns import build_campaign_summary

NAME = "campaigns"
OWNER = "Marketing Operations"


def extract(html, url):
    """Read the page and return a list of records."""
    return extract_campaigns(html, url)


def compare(old, new):
    """Compare two lists of records and return the list of changes."""
    return compare_campaigns(old, new)


def summarize(changes):
    """Turn the changes into a report. Return (report_text, status)."""
    return build_campaign_summary(changes)