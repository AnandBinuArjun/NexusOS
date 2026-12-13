import { expect, test } from "@playwright/test";

test.describe("Extended Business Modules & Cross-Tenant Isolation E2E", () => {
  test("Projects, HR & Leave, Inventory & POs, Compliance & DSR, and cross-tenant 403 denial", async ({
    page,
  }) => {
    await page.goto("/login");
    await page.getByRole("button", { name: /Show local demo personas/i }).click();
    await page.getByRole("button", { name: "Sign in", exact: true }).first().click();
    await expect(page).toHaveURL(/\/dashboard/);

    const suffix = Date.now().toString().slice(-5);

    // Projects & Tasks
    await page.getByRole("link", { name: "Projects" }).click();
    await expect(page.getByRole("heading", { name: "Projects & Tasks" })).toBeVisible();
    await page.getByPlaceholder(/Project name/i).fill(`E2E Rollout ${suffix}`);
    await page.getByRole("button", { name: "Create Project" }).click();
    await expect(page.getByText(`E2E Rollout ${suffix}`).first()).toBeVisible();
    await page.getByPlaceholder(/New task title/i).fill(`Kickoff ${suffix}`);
    await page.getByRole("button", { name: "Add Task" }).click();
    await expect(page.getByText(`Kickoff ${suffix}`)).toBeVisible();

    // HR & Leave
    await page.getByRole("link", { name: "HR & Leave" }).click();
    await expect(page.getByRole("heading", { name: "HR & Leave" })).toBeVisible();
    await page.getByPlaceholder("Full name").fill(`Ada Test ${suffix}`);
    await page.getByPlaceholder("Department").fill("Engineering");
    await page.getByPlaceholder("Job title").fill("Staff Engineer");
    await page.getByRole("button", { name: "Add Employee" }).click();
    await expect(page.getByText(`Ada Test ${suffix}`).first()).toBeVisible();

    // Inventory & POs
    await page.getByRole("link", { name: "Inventory & POs" }).click();
    await expect(page.getByRole("heading", { name: "Inventory & Purchase Orders" })).toBeVisible();
    await page.getByPlaceholder(/SKU/i).fill(`SKU-${suffix}`);
    await page.getByPlaceholder("Item name").fill("Server Rack Unit");
    await page.getByRole("button", { name: "Add SKU" }).click();
    await expect(page.getByText(`SKU-${suffix}`)).toBeVisible();
    await page.getByPlaceholder("Supplier name").fill(`Acme Supply ${suffix}`);
    await page.getByRole("button", { name: "Create PO" }).click();
    await expect(page.getByText(`Acme Supply ${suffix}`)).toBeVisible();

    // Compliance & DSR
    await page.getByRole("link", { name: "Compliance & DSR" }).click();
    await expect(page.getByRole("heading", { name: "Compliance & DSR" })).toBeVisible();
    await page.getByPlaceholder("contact@example.com").fill(`consent-${suffix}@example.com`);
    await page.getByRole("button", { name: "Save Consent" }).click();
    await expect(page.getByText(`consent-${suffix}@example.com`)).toBeVisible();
    await page.getByPlaceholder("subject@example.com").fill(`dsr-${suffix}@example.com`);
    await page.getByRole("button", { name: "Create DSR" }).click();
    await expect(page.getByText(`dsr-${suffix}@example.com`)).toBeVisible();

    // Cross-tenant API denial check: Alice (acme-demo) cannot switch to globex-demo.
    const status = await page.evaluate(async () => {
      const res = await fetch("http://localhost:8000/api/v1/crm/accounts", {
        credentials: "include",
        headers: { "X-Tenant-Id": "globex-demo" },
      });
      return res.status;
    });
    expect(status).toBe(403);
  });
});
