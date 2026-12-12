"""SSRF protection guard for outbound webhooks, connectors, and approved URL ingestion.

Enforces:
- HTTP(S) schemes only
- Blocked internal/metadata hostnames
- Literal AND DNS-resolved private/loopback/link-local/reserved/multicast IPv4 & IPv6 blocking
- Safe httpx client factory disabling redirects by default to prevent 302 SSRF bypasses
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import httpx

BLOCKED_HOSTNAMES = frozenset({
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata",
})


def _assert_public_ip(ip_str: str) -> None:
    ip = ipaddress.ip_address(ip_str)
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
        raise ValueError(f"Blocked non-public IP address '{ip}'.")


def validate_outbound_url(url: str, *, resolve_dns: bool = False) -> str:
    """Validate that an outbound URL is safe against SSRF. Raises ValueError if blocked."""
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError(f"Blocked URL scheme '{parsed.scheme}'; only http/https are permitted.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("URL must include a hostname.")
    if host in BLOCKED_HOSTNAMES or host.endswith(".local"):
        raise ValueError(f"Blocked internal hostname '{host}'.")

    # Reject literal private/loopback/link-local/reserved IPs.
    try:
        _assert_public_ip(host)
        return url.strip()
    except ValueError as exc:
        if "Blocked non-public IP" in str(exc):
            raise

    # Optionally resolve DNS and verify every returned A/AAAA address is public.
    if resolve_dns:
        port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise ValueError(f"Could not resolve hostname '{host}': {exc}") from exc
        if not infos:
            raise ValueError(f"Hostname '{host}' resolved to no addresses.")
        for info in infos:
            resolved_ip = str(info[4][0])
            _assert_public_ip(resolved_ip)

    return url.strip()


def build_safe_http_client(*, timeout_seconds: float = 10.0) -> httpx.Client:
    """Return an httpx.Client configured with strict timeouts and redirects disabled."""
    return httpx.Client(
        timeout=httpx.Timeout(timeout_seconds),
        follow_redirects=False,
        trust_env=False,  # Prevents HTTP(S)_PROXY env bypasses in hardened environments.
    )
