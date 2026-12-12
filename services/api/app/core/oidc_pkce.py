"""OIDC Authorization Code Flow with PKCE (RFC 7636) helpers.

Uses CSPRNG verifiers, S256 code challenges, state, and nonce values with
constant-time state comparison to prevent CSRF and authorization-code interception.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from urllib.parse import urlencode


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


@dataclass(frozen=True)
class PKCEAuthRequest:
    authorization_url: str
    code_verifier: str
    code_challenge: str
    state: str
    nonce: str


def generate_code_challenge_s256(code_verifier: str) -> str:
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return _b64url(digest)


def build_oidc_authorization_request(
    *,
    authorization_endpoint: str,
    client_id: str,
    redirect_uri: str,
    scope: str = "openid email profile",
    prompt: str | None = None,
    acr_values: str | None = None,
) -> PKCEAuthRequest:
    code_verifier = _b64url(secrets.token_bytes(32))
    code_challenge = generate_code_challenge_s256(code_verifier)
    state = _b64url(secrets.token_bytes(24))
    nonce = _b64url(secrets.token_bytes(24))

    params: dict[str, str] = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": scope,
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    if prompt:
        params["prompt"] = prompt
    if acr_values:
        params["acr_values"] = acr_values
    sep = "&" if "?" in authorization_endpoint else "?"
    return PKCEAuthRequest(
        authorization_url=f"{authorization_endpoint}{sep}{urlencode(params)}",
        code_verifier=code_verifier,
        code_challenge=code_challenge,
        state=state,
        nonce=nonce,
    )


def verify_oidc_state(expected_state: str, returned_state: str) -> bool:
    if not expected_state or not returned_state:
        return False
    return hmac.compare_digest(expected_state, returned_state)
