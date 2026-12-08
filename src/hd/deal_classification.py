"""Deterministic deal classification; no prediction of unobserved prices."""


def classify(record):
    price = record.get("price_cents")
    discount = record.get("discount_percent")
    clearance = record.get("clearance_observed") is True
    flags = []
    if record.get("stale"):
        return {"tier": "stale", "flags": [], "priority": 0}
    if record.get("price_evidence") != "observed" or not isinstance(price, int) or price <= 0:
        return {"tier": "unknown_price", "flags": [], "priority": 0}
    for threshold in (100, 500, 1000, 2500, 5000):
        if price < threshold:
            flags.append(f"under_{threshold}_cents")
    if clearance:
        flags.append("clearance")
    if record.get("in_stock") is False:
        flags.append("reported_out_of_stock")
    elif record.get("in_stock") is True:
        flags.append("reported_in_stock")
    if price == 1:
        tier, priority = "observed_penny", 100
    elif isinstance(discount, int) and 95 <= discount <= 100:
        tier, priority = "discount_95", 95
    elif isinstance(discount, int) and 90 <= discount < 95:
        tier, priority = "discount_90", 90
    elif isinstance(discount, int) and 75 <= discount < 90:
        tier, priority = "discount_75", 75
    elif isinstance(discount, int) and 50 <= discount < 75:
        tier, priority = "discount_50", 50
    elif clearance:
        tier, priority = "clearance", 30
    else:
        tier, priority = "observed_price", 10
    if clearance and price > 1 and isinstance(discount, int) and 90 <= discount <= 100:
        flags.append("deep_clearance_review")
    return {"tier": tier, "flags": flags, "priority": priority}
