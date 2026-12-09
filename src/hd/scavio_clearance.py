"""Normalize permitted Scavio Home Depot clearance response files.

No network calls, credit purchases, or automatic scanning.
Provider-reported prices are not register verification.
"""
import re
from datetime import datetime, timezone
from hd.feed_import import build_feed, money, timestamp


def normalize_page(payload, store_id, *, now=None):
    now = now or datetime.now(timezone.utc)
    if not isinstance(store_id, str) or not re.fullmatch(r"[0-9]{1,10}", store_id):
        raise ValueError("Invalid store number")
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict) or data.get("store_id") != store_id:
        raise ValueError("Unexpected store in response")
    observed = timestamp(data["retrieved_at"])
    if observed > now:
        raise ValueError("Future observation")
    products = data.get("products")
    if not isinstance(products, list) or len(products) > 24:
        raise ValueError("Invalid product page")
    rows = []
    for p in products:
        if not isinstance(p, dict):
            raise ValueError("Invalid product")
        # Item identity field must be confirmed against a live sample.
        item = p.get("item_id")
        if not isinstance(item, str) or not re.fullmatch(r"[0-9]{1,20}", item):
            raise ValueError("Missing confirmed item identity")
        regular, clearance = money(p.get("price")), money(p.get("clearance_price"))
        if not regular or not clearance or clearance >= regular:
            continue
        if (regular-clearance)*100 < 80*regular:
            continue
        quantity = p.get("store_quantity")
        if type(quantity) is not int or quantity < 1:
            continue
        rows.append({"retailer":"home_depot", "store_id":store_id,
                     "store_name":data.get("store_name"), "item_id":item,
                     "title":p.get("title"), "brand":p.get("brand"),
                     "currency":"USD", "observed_at":observed.isoformat(),
                     "price":p["clearance_price"], "original_price":p["price"],
                     "clearance":True, "in_stock":True,
                     "catalog_region":data.get("category")})
    return build_feed(rows, "Scavio reported clearance", now=now)
