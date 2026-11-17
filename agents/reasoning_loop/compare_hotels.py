PRICE_THRESHOLD = 0.05  # 5%: smaller price moves are treated as noise


def _row(rec, kind, detail, confidence):
    return {"name": f"{rec['name']} ({rec['room']})", "kind": kind,
            "detail": detail, "confidence": confidence}


def compare_hotels(old, new):
    old_map = {r["key"]: r for r in old}
    new_map = {r["key"]: r for r in new}
    changes = []

    for key, n in new_map.items():
        o = old_map.get(key)
        if o is None:
            changes.append(_row(n, "new", f"New listing: {n['price_text']}", n["confidence"]))
            continue

        confidence = min(o["confidence"], n["confidence"])

        # Price went from unknown to known (or the other way round)
        if (o["price"] is None) != (n["price"] is None):
            changes.append(_row(n, "missing_data",
                                f"Price was '{o['price_text']}', now '{n['price_text']}'", confidence))
            continue

        differences = []
        noise = None
        if o["price"] is not None:
            pct = (n["price"] - o["price"]) / o["price"]
            if abs(pct) >= PRICE_THRESHOLD:
                differences.append(f"price Rs {o['price']:,.0f} -> Rs {n['price']:,.0f} ({pct:+.1%})")
            elif pct != 0:
                noise = f"Small price move {pct:+.1%} (under {PRICE_THRESHOLD:.0%}, ignored)"
        if o["availability"] != n["availability"]:
            differences.append(f"availability {o['availability']} -> {n['availability']}")

        if differences:
            changes.append(_row(n, "changed", "; ".join(differences), confidence))
        elif noise:
            changes.append(_row(n, "noise", noise, confidence))
        else:
            changes.append(_row(n, "unchanged", "No change", confidence))

    for key in old_map.keys() - new_map.keys():
        o = old_map[key]
        changes.append(_row(o, "removed", f"Listing removed (was {o['price_text']})", o["confidence"]))

    return changes