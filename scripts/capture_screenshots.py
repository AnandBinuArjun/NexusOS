"""Capture real 1440x900 PNG screenshots of the live running NexusOS web app.

Uses Playwright driving the system Google Chrome binary (no extra browser download needed).
"""

from __future__ import annotations

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("E2E_BASE_URL", "http://localhost:3000")
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT_ROOT = Path(__file__).resolve().parents[1] / "docs" / "assets" / "screenshots"

ROUTES = [
    ("/dashboard", "dashboard/dashboard.png"),
    ("/crm/leads", "crm/leads.png"),
    ("/crm/accounts", "crm/accounts.png"),
    ("/crm/pipeline", "crm/pipeline.png"),
    ("/sales/quotes", "sales/quotes.png"),
    ("/support/inbox", "support/inbox.png"),
    ("/knowledge", "knowledge/knowledge.png"),
    ("/ai/agents", "ai/ai-gateway.png"),
    ("/approvals", "security/approvals.png"),
    ("/automations/runs", "automation/workflow-runs.png"),
    ("/reports", "analytics/reports.png"),
    ("/audit", "security/audit.png"),
    ("/settings/integrations", "settings/integrations.png"),
    ("/settings/security", "settings/security.png"),
]


def main() -> None:
    with sync_playwright() as p:
        launch_kwargs = {"headless": True}
        if Path(CHROME_PATH).exists():
            launch_kwargs["executable_path"] = CHROME_PATH
        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = context.new_page()

        # 1. Login page (synthetic demo personas)
        page.goto(f"{BASE_URL}/login", wait_until="networkidle")
        page.wait_for_selector("table", timeout=15000)
        login_path = OUT_ROOT / "authentication" / "login.png"
        login_path.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(login_path), full_page=True)
        print(f"Captured /login -> {login_path.relative_to(OUT_ROOT)}")

        # Sign in as Alice Vance (acme-demo tenant_admin) so all screenshots show live tenant data.
        alice_row = page.locator("tr", has_text="alice@acme.demo.invalid")
        alice_row.get_by_role("button", name="Sign in").click()
        page.wait_for_url("**/dashboard", timeout=15000)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(600)

        for route, rel_out in ROUTES:
            page.goto(f"{BASE_URL}{route}", wait_until="networkidle")
            page.wait_for_timeout(600)
            out_path = OUT_ROOT / rel_out
            out_path.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(out_path), full_page=True)
            print(f"Captured {route} -> {rel_out}")

        browser.close()


if __name__ == "__main__":
    main()
