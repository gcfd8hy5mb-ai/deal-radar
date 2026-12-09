"""Offline store directory; location records do not imply clearance coverage."""
import math
import re
from datetime import datetime, timezone


def coordinate(value, maximum):
    if isinstance(value, bool):
        raise ValueError("Invalid coordinate")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid coordinate") from exc
    if not math.isfinite(number) or abs(number) > maximum:
        raise ValueError("Invalid coordinate")
    return number


def text_field(row, field):
    value = row.get(field)
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ValueError("Invalid " + field)
    return value.strip()


def build_directory(rows, provider):
    if not isinstance(rows, list) or len(rows) > 50000:
        raise ValueError("Invalid store list")
    provider = text_field({"provider": provider}, "provider")
    stores = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid store")
        store = {k: text_field(row, k) for k in
                 ("retailer", "store_id", "store_name", "address", "zip")}
        if not re.fullmatch(r"[0-9]{5}", store["zip"]):
            raise ValueError("Invalid ZIP")
        store["retailer"] = store["retailer"].lower()
        store["latitude"] = coordinate(row.get("latitude"), 90)
        store["longitude"] = coordinate(row.get("longitude"), 180)
        store["source_provider"] = provider
        key = (store["retailer"], store["store_id"])
        if key in stores and stores[key] != store:
            raise ValueError("Conflicting store identity")
        stores[key] = store
    return {"schema_version": 1, "source": "store_directory",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "stores": list(stores.values())}


def distance_miles(lat1, lon1, lat2, lon2):
    lat1, lat2 = map(math.radians, (coordinate(lat1, 90), coordinate(lat2, 90)))
    lon1, lon2 = map(math.radians, (coordinate(lon1, 180), coordinate(lon2, 180)))
    h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 3958.76 * 2 * math.asin(math.sqrt(min(1, max(0, h))))


def nearby(directory, latitude, longitude, radius=25):
    if isinstance(radius, bool) or not isinstance(radius, (int, float)) or not math.isfinite(radius) or not 0 < radius <= 100:
        raise ValueError("Radius must be between 0 and 100 miles")
    latitude, longitude = coordinate(latitude, 90), coordinate(longitude, 180)
    matches = []
    for store in directory["stores"]:
        distance = distance_miles(latitude, longitude, store["latitude"], store["longitude"])
        if distance <= radius:
            matches.append(dict(store, distance_miles=distance))
    return sorted(matches, key=lambda row: (row["distance_miles"], row["retailer"], row["store_id"]))
