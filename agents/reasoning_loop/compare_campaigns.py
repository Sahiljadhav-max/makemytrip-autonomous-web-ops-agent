def _fmt_discount(kind, value):
    if value is None:
        return "none"
    return f"{value:g}%" if kind == "percent" else f"Rs {value:,.0f}"


def _row(rec, kind, detail, confidence):
    return {"name": rec["headline"], "kind": kind, "detail": detail, "confidence": confidence}


def compare_campaigns(old, new):
    old_map = {r["key"]: r for r in old}
    new_map = {r["key"]: r for r in new}
    changes = []

    for key, n in new_map.items():
        o = old_map.get(key)
        if o is None:
            changes.append(_row(n, "new", f"New campaign: {n['offer_text']} ({n['placement']})", n["confidence"]))
            continue

        confidence = min(o["confidence"], n["confidence"])

        # End date went from unknown to known (or the other way round)
        if (o["valid_till"] is None) != (n["valid_till"] is None):
            changes.append(_row(n, "missing_data",
                                f"End date was '{o['valid_text']}', now '{n['valid_text']}'", confidence))
            continue

        diffs = []
        if o["headline_norm"] != n["headline_norm"]:
            diffs.append(f"headline '{o['headline']}' -> '{n['headline']}'")
        if (o["discount_type"], o["discount_value"]) != (n["discount_type"], n["discount_value"]):
            diffs.append(f"discount {_fmt_discount(o['discount_type'], o['discount_value'])} -> "
                         f"{_fmt_discount(n['discount_type'], n['discount_value'])}")
        elif o["offer_norm"] != n["offer_norm"]:
            diffs.append(f"offer wording '{o['offer_text']}' -> '{n['offer_text']}'")
        if o["cta_norm"] != n["cta_norm"]:
            diffs.append(f"button '{o['cta']}' -> '{n['cta']}'")
        if o["valid_till"] != n["valid_till"]:
            diffs.append(f"end date {o['valid_till']} -> {n['valid_till']}")
        if o["placement_norm"] != n["placement_norm"]:
            diffs.append(f"placement {o['placement']} -> {n['placement']}")

        if diffs:
            changes.append(_row(n, "changed", "; ".join(diffs), confidence))
        elif any(o[f] != n[f] for f in ("headline", "offer_text", "cta", "placement")):
            changes.append(_row(n, "formatting", "Only capital letters or spacing differ (ignored)", confidence))
        else:
            changes.append(_row(n, "unchanged", "No change", confidence))

    for key in old_map.keys() - new_map.keys():
        o = old_map[key]
        changes.append(_row(o, "removed", f"Campaign removed (was {o['placement']}: {o['offer_text']})",
                            o["confidence"]))

    return changes