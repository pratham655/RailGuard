import pytest
from starlette.requests import Request

from app.core.rate_limiter import extract_client_ip


def make_request(
    *,
    peer: str = "198.51.100.24",
    forwarded: str | None = None,
) -> Request:
    headers = []
    if forwarded is not None:
        headers.append((b"x-forwarded-for", forwarded.encode("ascii")))
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/",
            "raw_path": b"/",
            "query_string": b"",
            "headers": headers,
            "client": (peer, 12345),
            "server": ("testserver", 80),
        }
    )


def test_forwarded_header_is_ignored_when_no_trusted_proxies_are_configured(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "TRUSTED_PROXY_CIDRS", [])
    request = make_request(
        peer="198.51.100.24",
        forwarded="203.0.113.99",
    )

    assert extract_client_ip(request) == "198.51.100.24"


def test_forwarded_header_is_ignored_for_an_untrusted_peer(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "TRUSTED_PROXY_CIDRS", ["10.0.0.0/8"])
    request = make_request(
        peer="198.51.100.24",
        forwarded="203.0.113.99",
    )

    assert extract_client_ip(request) == "198.51.100.24"


def test_trusted_proxy_chain_resolves_first_untrusted_hop_from_right(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(
        settings,
        "TRUSTED_PROXY_CIDRS",
        ["10.0.0.0/8", "192.0.2.0/24"],
    )
    request = make_request(
        peer="10.0.0.2",
        forwarded="203.0.113.8, 192.0.2.10",
    )

    assert extract_client_ip(request) == "203.0.113.8"


def test_malformed_forwarded_chain_falls_back_to_peer(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "TRUSTED_PROXY_CIDRS", ["10.0.0.0/8"])
    request = make_request(
        peer="10.0.0.2",
        forwarded="203.0.113.8, not-an-ip",
    )

    assert extract_client_ip(request) == "10.0.0.2"


def test_trusted_proxy_supports_ipv6_client_and_proxy(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "TRUSTED_PROXY_CIDRS", ["2001:db8:ffff::/48"])
    request = make_request(
        peer="2001:db8:ffff::2",
        forwarded="2001:db8::1234",
    )

    assert extract_client_ip(request) == "2001:db8::1234"


def test_missing_forwarded_header_returns_peer_even_when_proxy_is_trusted(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "TRUSTED_PROXY_CIDRS", ["10.0.0.0/8"])
    request = make_request(peer="10.0.0.2")

    assert extract_client_ip(request) == "10.0.0.2"


@pytest.mark.asyncio
async def test_offline_fallback_uses_bounded_lru_bucket_store(monkeypatch):
    from app.core import rate_limiter
    from app.core.config import settings

    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(rate_limiter.db_manager, "is_connected", False)
    monkeypatch.setattr(rate_limiter.db_manager, "db", None)

    request = make_request(peer="198.51.100.24")
    request.scope["path"] = "/api/v1/test"

    await rate_limiter.enforce_rate_limit(
        scope="proxy-regression",
        request=request,
        max_requests=5,
        window_seconds=60,
    )

    from collections import OrderedDict
    assert isinstance(rate_limiter._local_buckets, OrderedDict)
    assert len(rate_limiter._local_buckets) == 1
