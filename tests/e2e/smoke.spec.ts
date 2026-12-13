import { expect, test } from "@playwright/test";

test("sign in via local dev persona, view dashboard, navigate CRM leads, and sign out", async ({
  page,
}) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: /NexusOS Sign In/i })).toBeVisible();
  await expect(page.getByText(/LOCAL DEV \/ TEST ONLY/i)).toBeVisible();

  await page.getByRole("button", { name: /Show local demo personas/i }).click();
  await page.getByRole("button", { name: "Sign in", exact: true }).first().click();
  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();

  await page.getByRole("link", { name: "Leads", exact: true }).click();
  await expect(page).toHaveURL(/\/crm\/leads/);
  await expect(page.getByRole("heading", { name: "Leads" })).toBeVisible();

  await page.getByRole("button", { name: /Sign out/i }).click();
  await expect(page).toHaveURL(/\/login/);
});
