import pytest
from hd.waltrack_client import fetch_history, request_json


def mock_request(used=0, limit=200, returned_id="123"):
    calls = []
    def request(path, key):
        calls.append(path)
        assert key == "fixture-key"
        if path == "/account":
            return {"api_requests_used": used, "api_requests_limit": limit}
        assert path == "/history?item_id=123&marketplace=com&days=30"
        return {"item_id": returned_id, "marketplace": "com",
                "currency": "USD", "history": []}
    return request, calls


def test_read_only_history():
    request, calls = mock_request()
    result = fetch_history("123", "fixture-key", request=request)
    assert len(calls) == 2
    assert result["local_clearance_verified"] is False
    assert result["store_id"] is None


@pytest.mark.parametrize("used,limit", [(200, 200), (250, 500), (50, 50),
                                        (None, 200), (False, 200), (-1, 200),
                                        (0, None), (0, 0)])
def test_quota_blocks_history(used, limit):
    request, calls = mock_request(used, limit)
    with pytest.raises(ValueError):
        fetch_history("123", "fixture-key", request=request)
    assert calls == ["/account"]


def test_wrong_product():
    request, _ = mock_request(returned_id="456")
    with pytest.raises(ValueError, match="different item"):
        fetch_history("123", "fixture-key", request=request)


def test_bad_id_no_request():
    request, calls = mock_request()
    with pytest.raises(ValueError):
        fetch_history("abc", "fixture-key", request=request)
    assert not calls


def test_no_write_endpoint():
    with pytest.raises(ValueError, match="Only account"):
        request_json("/products", "fixture-key")


def test_missing_key():
    with pytest.raises(ValueError, match="WALTRACK_API_KEY"):
        request_json("/account", "")
