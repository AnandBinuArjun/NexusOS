"""Security regression tests for SSRF outbound URL guard (THREAT_MODEL T-15)."""

from __future__ import annotations

import pytest

from app.core.ssrf import validate_outbound_url


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://169.254.169.254/latest/meta-data/",
        "http://127.0.0.1:8000/healthz",
        "http://localhost/admin",
        "http://10.0.0.1/internal",
        "http://192.168.1.5/router",
        "http://[::1]/secret",
        "file:///etc/passwd",
        "ftp://example.com/file",
        "http://metadata.google.internal/computeMetadata/v1/",
    ],
)
def test_ssrf_guard_blocks_internal_and_unsafe_urls(bad_url: str):
    with pytest.raises(ValueError):
        validate_outbound_url(bad_url)


def test_ssrf_guard_allows_public_https_url():
    assert validate_outbound_url("https://api.example.com/webhooks/events") == "https://api.example.com/webhooks/events"


def test_ssrf_guard_blocks_dns_rebinding_to_private_ip(monkeypatch):
    import socket

    def fake_getaddrinfo(_host, _port, **_kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.20.30.40", 443))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    with pytest.raises(ValueError, match="Blocked non-public IP"):
        validate_outbound_url("https://evil.example.com/hook", resolve_dns=True)


def test_safe_http_client_disables_redirects_and_env_proxies():
    from app.core.ssrf import build_safe_http_client

    client = build_safe_http_client(timeout_seconds=5.0)
    try:
        assert client.follow_redirects is False
        assert client.trust_env is False
    finally:
        client.close()
