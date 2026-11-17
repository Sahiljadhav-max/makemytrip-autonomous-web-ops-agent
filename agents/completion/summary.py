LOW_CONFIDENCE = 0.7
OWNER = "Growth / Marketing"
LABEL = {"new": "NEW", "changed": "CHANGED", "removed": "REMOVED"}


def build_summary(changes, competitor="SkyNest Holidays"):
    """Turn the list of changes into a short report. Return (report_text, status)."""
    # 1. Sort the changes into groups
    needs_review = [c for c in changes
                    if c["kind"] == "missing_data" or c["confidence"] < LOW_CONFIDENCE]
    relevant = [c for c in changes
                if c["kind"] in LABEL and c not in needs_review]
    unchanged = [c for c in changes
                 if c["kind"] == "unchanged" and c not in needs_review]

    # 2. Write the report line by line
    lines = [
        f"Competitor offer report: {competitor}",
        f"Owner: {OWNER}",
        f"Result: {len(relevant)} business-relevant change(s), "
        f"{len(needs_review)} need human confirmation, {len(unchanged)} unchanged.",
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
        lines += ["", "Why it matters: competitor discounts, deadlines, and new or removed offers "
                      "can affect our own campaign pricing and timing."]

    # 3. Decide the run status
    status = "pending_review" if needs_review else "completed"
    return "\n".join(lines), status