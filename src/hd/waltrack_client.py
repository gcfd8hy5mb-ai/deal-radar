"""Explicit local lookup of existing Walmart marketplace price history.

Requires WALTRACK_API_KEY in the environment. No tracking, purchases, upgrades,
automatic retries, or scheduled calls. Never deploy this key to a browser.
"""
import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

from hd.feed_import import MAX_BYTES
from hd.deal_export import write_export
from hd.waltrack_history import normalize_history

BASE = "https://www.waltrack.dev/api/v1"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(path, key, *, opener=None):
    if path != "/account" and not path.startswith("/history?"):
        raise ValueError("Only account and historical reads allowed")
    if not key or any(c.isspace() for c in key):
        raise ValueError("Set WALTRACK_API_KEY locally")
    opener = opener or build_opener(NoRedirect())
    req = Request(BASE + path, headers={"Authorization": "Bearer " + key,
                                       "Accept": "application/json"}, method="GET")
    try:
        with opener.open(req, timeout=15) as response:
            raw = response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        raise ValueError(f"Waltrack HTTP {exc.code}; no automatic retry") from None
    except (URLError, TimeoutError):
        raise ValueError("Waltrack connection unavailable") from None
    if len(raw) > MAX_BYTES:
        raise ValueError("Response too large")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError):
        raise ValueError("Invalid provider response") from None
    if not isinstance(data, dict):
        raise ValueError("Invalid provider response")
    return data


def fetch_history(item_id, key, *, request=request_json):
    if not isinstance(item_id, str) or not item_id.isascii() or not item_id.isdigit() or len(item_id) > 30:
        raise ValueError("Expected Walmart numeric item ID")
    account = request("/account", key)
    used, limit = account.get("api_requests_used"), account.get("api_requests_limit")
    if type(used) is not int or type(limit) is not int or used < 0 or limit < 1:
        raise ValueError("Cannot verify account request quota")
    if used >= min(limit, 200):
        raise ValueError("Monthly lookup budget exhausted")
    query = urlencode({"item_id": item_id, "marketplace": "com", "days": 30})
    payload = request("/history?" + query, key)
    if payload.get("item_id") != item_id:
        raise ValueError("Provider returned a different item")
    return normalize_history(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("item_id")
    parser.add_argument("--output", type=Path, default=Path("private-exports/waltrack-history.json"))
    args = parser.parse_args()
    try:
        key = os.environ.get("WALTRACK_API_KEY", "")
        if not key:
            raise ValueError("Set WALTRACK_API_KEY in your local environment")
        result = fetch_history(args.item_id, key)
        write_export(result, args.output)
    except (ValueError, TypeError, OSError) as exc:
        parser.error(str(exc))
    print("Saved marketplace history locally. No local clearance price verified.")


if __name__ == "__main__":
    main()
