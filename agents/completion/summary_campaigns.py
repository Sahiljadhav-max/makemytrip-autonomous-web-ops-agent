LOW_CONFIDENCE = 0.7
OWNER = "Marketing Operations"
LABEL = {"new": "NEW", "changed": "CHANGED", "removed": "REMOVED"}


def build_campaign_summary(changes, source="SkyNest Holidays"):
    """Turn campaign changes into a short report. Return (report_text, status)."""
    needs_review = [c for c in changes
                    if c["kind"] == "missing_data" or c["confidence"] < LOW_CONFIDENCE]
    relevant = [c for c in changes
                if c["kind"] in LABEL and c not in needs_review]
    formatting = [c for c in changes if c["kind"] == "formatting" and c not in needs_review]
    unchanged = [c for c in changes if c["kind"] == "unchanged" and c not in needs_review]

    lines = [
        f"Campaign page report: {source}",
        f"Owner: {OWNER}",
        f"Result: {len(relevant)} business-relevant change(s), {len(needs_review)} need human "
        f"confirmation, {len(formatting)} formatting-only change(s) ignored, {len(unchanged)} unchanged.",
        "",
    ]

    if relevant:
        lines.append("What changed:")
        for c in relevant:
            lines.append(f"- [{LABEL[c['kind']]}] {c['name']}: {c['detail']} (confidence {c['confidence']})")
    else:
        lines.append("No confirmed changes since the last run.")

    if needs_review:
        lines += ["", "Needs human confirmation before any action:"]
        for c in needs_review:
            lines.append(f"- {c['name']}: {c['detail']} (confidence {c['confidence']})")

    if relevant:
        lines += ["", "Why it matters: changes in headlines, discounts, placement, and deadlines show how "
                      "a competitor is shifting its promotions, and may call for a response on our own campaign pages."]

    status = "pending_review" if needs_review else "completed"
    return "\n".join(lines), status