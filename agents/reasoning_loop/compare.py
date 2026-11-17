def compare(old, new):
    """Compare two lists of records. Return a list of what happened to each offer."""
    old_map = {r["name"].strip().lower(): r for r in old}
    new_map = {r["name"].strip().lower(): r for r in new}
    changes = []

    # Go through today's offers
    for key, n in new_map.items():
        o = old_map.get(key)

        if o is None:
            changes.append({"name": n["name"], "kind": "new",
                            "detail": f"New offer: {n['discount_text']}",
                            "confidence": n["confidence"]})
            continue

        confidence = min(o["confidence"], n["confidence"])

        # Did we go from "unknown" to "known" (or the other way round)?
        if (o["discount_value"] is None) != (n["discount_value"] is None):
            changes.append({"name": n["name"], "kind": "missing_data",
                            "detail": f"Discount was '{o['discount_text']}', now '{n['discount_text']}'",
                            "confidence": confidence})
            continue

        # Otherwise look for real differences
        differences = []
        if (o["discount_type"], o["discount_value"]) != (n["discount_type"], n["discount_value"]):
            differences.append(f"discount {o['discount_text']} -> {n['discount_text']}")
        if o["valid_till"] != n["valid_till"]:
            differences.append(f"validity {o['valid_till']} -> {n['valid_till']}")

        if differences:
            changes.append({"name": n["name"], "kind": "changed",
                            "detail": "; ".join(differences), "confidence": confidence})
        else:
            changes.append({"name": n["name"], "kind": "unchanged",
                            "detail": "No change", "confidence": confidence})

    # Go through yesterday's offers that are no longer there
    for key in old_map.keys() - new_map.keys():
        o = old_map[key]
        changes.append({"name": o["name"], "kind": "removed",
                        "detail": f"Offer removed (was {o['discount_text']})",
                        "confidence": o["confidence"]})

    return changes