"""Provider-independent transactional email adapter for NexusOS.

Strict safety guarantees:
- NEVER sends real external email unless EMAIL_PROVIDER is explicitly configured
  (e.g. 'resend') with a valid API key and sender address.
- Uses SSRF-guarded HTTP client (no redirects, no proxy env vars).
- Returns delivery status ('sandbox_logged', 'sent', 'manual_only', 'failed')
  without ever logging raw invitation tokens in structured metadata.
"""

from __future__ import annotations

import html
import logging
from dataclasses import dataclass

from app.core.config import get_settings
from app.core.ssrf import build_safe_http_client

logger = logging.getLogger("nexusos.email")


@dataclass(frozen=True)
class EmailResult:
    provider: str
    status: str  # sandbox_logged | sent | manual_only | failed
    message_id: str | None = None


def render_invitation_email(
    *,
    workspace_name: str,
    role_code: str,
    invite_url: str,
    expires_days: int,
) -> tuple[str, str, str]:
    """Return (subject, plain_text, html_body) for a workspace invitation."""
    safe_ws = html.escape(workspace_name)
    safe_role = html.escape(role_code)
    safe_url = html.escape(invite_url, quote=True)
    subject = f"You have been invited to join {workspace_name} on NexusOS"
    text_body = (
        f"You have been invited to join the '{workspace_name}' workspace on NexusOS as '{role_code}'.\n\n"
        f"Accept your invitation (expires in {expires_days} days):\n{invite_url}\n\n"
        "If you did not expect this invitation, you can safely ignore this email."
    )
    html_body = (
        "<div style=\"font-family:Inter,Arial,sans-serif;max-width:560px;margin:0 auto;padding:24px;color:#0F172A;\">"
        "<h2 style=\"margin:0 0 12px;\">NexusOS Workspace Invitation</h2>"
        f"<p style=\"color:#475569;line-height:1.5;\">You have been invited to join <strong>{safe_ws}</strong> "
        f"as <strong>{safe_role}</strong>.</p>"
        f"<p style=\"margin:24px 0;\"><a href=\"{safe_url}\" "
        "style=\"background:#2563EB;color:#FFFFFF;padding:10px 18px;border-radius:6px;text-decoration:none;font-weight:600;\">"
        "Accept Invitation</a></p>"
        f"<p style=\"font-size:12px;color:#64748B;\">This single-use link expires in {expires_days} days. "
        "If you were not expecting this invitation, you can ignore this message.</p>"
        "</div>"
    )
    return subject, text_body, html_body


def send_transactional_email(
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
    event_tag: str = "transactional",
) -> EmailResult:
    """Send an email through the configured provider or fall back safely to manual/sandbox."""
    settings = get_settings()
    provider = settings.email_provider.lower().strip()

    if provider == "sandbox" and settings.environment in {"local", "test"}:
        logger.info(
            "email_sandbox_logged",
            extra={"event_tag": event_tag, "recipient_domain": to_email.split("@")[-1]},
        )
        return EmailResult(provider="sandbox", status="sandbox_logged", message_id="sandbox-local")

    if provider == "resend":
        if not settings.email_api_key or not settings.email_from_address:
            logger.warning("email_provider_misconfigured", extra={"provider": "resend"})
            return EmailResult(provider="resend", status="manual_only")
        try:
            with build_safe_http_client(timeout_seconds=10.0) as client:
                resp = client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {settings.email_api_key}"},
                    json={
                        "from": settings.email_from_address,
                        "to": [to_email],
                        "subject": subject,
                        "text": text_body,
                        "html": html_body,
                    },
                )
            if resp.status_code in {200, 201}:
                data = resp.json()
                return EmailResult(provider="resend", status="sent", message_id=str(data.get("id") or ""))
            logger.warning("email_delivery_failed", extra={"provider": "resend", "status_code": resp.status_code})
            return EmailResult(provider="resend", status="failed")
        except Exception:
            logger.exception("email_delivery_exception", extra={"provider": "resend", "event_tag": event_tag})
            return EmailResult(provider="resend", status="failed")

    # Fail-closed default in staging/production when no outbound email provider is authorized.
    return EmailResult(provider="disabled", status="manual_only")
