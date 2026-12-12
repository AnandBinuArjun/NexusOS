"""SSRF protection guard for outbound webhooks, connectors, and approved URL ingestion.

Blocks non-HTTP(S) schemes, localhost, link-local metadata endpoints (169.254.169.254),
and private/loopback/reserved/multicast IPv4 and IPv6 addresses.
"""

from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

BLOCKED_HOSTNAMES = frozenset({
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata",
})


def validate_outbound_url(url: str) -> str:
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
        ip = ipaddress.ip_address(host)
    except ValueError:
        return url.strip()

    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
        raise ValueError(f"Blocked non-public IP address '{ip}'.")
    return url.strip()
