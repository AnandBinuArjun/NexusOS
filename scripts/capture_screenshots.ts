import { chromium } from "@playwright/test";
import fs from "fs";
import path from "path";

const BASE_URL = process.env.E2E_BASE_URL || "http://localhost:3000";

const ROUTES: Array<{ route: string; out: string }> = [
  { route: "/dashboard", out: "dashboard/dashboard.png" },
  { route: "/crm/leads", out: "crm/leads.png" },
  { route: "/crm/accounts", out: "crm/accounts.png" },
  { route: "/crm/pipeline", out: "crm/pipeline.png" },
  { route: "/sales/quotes", out: "sales/quotes.png" },
  { route: "/sales/orders", out: "sales/orders.png" },
  { route: "/finance/invoices", out: "finance/invoices.png" },
  { route: "/support/inbox", out: "support/inbox.png" },
  { route: "/knowledge", out: "knowledge/knowledge.png" },
  { route: "/ai/agents", out: "ai/ai-gateway.png" },
  { route: "/approvals", out: "security/approvals.png" },
  { route: "/automations/runs", out: "automation/workflow-runs.png" },
  { route: "/reports", out: "analytics/reports.png" },
  { route: "/audit", out: "security/audit.png" },
  { route: "/settings/integrations", out: "settings/integrations.png" },
  { route: "/settings/security", out: "settings/security.png" },
];

async function main() {
  const rootOut = path.resolve("docs/assets/screenshots");
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });

  await page.goto(`${BASE_URL}/login`, { waitUntil: "networkidle" });
  const loginOut = path.join(rootOut, "authentication/login.png");
  fs.mkdirSync(path.dirname(loginOut), { recursive: true });
  await page.screenshot({ path: loginOut, fullPage: true });

  await page.getByRole("button", { name: /Sign in/i }).first().click();
  await page.waitForURL(/\/dashboard/);

  for (const item of ROUTES) {
    await page.goto(`${BASE_URL}${item.route}`, { waitUntil: "networkidle" });
    const fullPath = path.join(rootOut, item.out);
    fs.mkdirSync(path.dirname(fullPath), { recursive: true });
    await page.screenshot({ path: fullPath, fullPage: true });
    console.log(`Captured ${item.route} -> ${item.out}`);
  }

  await browser.close();
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
