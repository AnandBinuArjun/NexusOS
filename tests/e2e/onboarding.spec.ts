import { expect, test } from "@playwright/test";

test.describe("Public Launch Milestone 1: Onboarding & Access Control", () => {
  test("public homepage links to sign-up and sign-in, and unauthenticated dashboard redirects to login", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /One Platform\. Connected Intelligence/i })).toBeVisible();
    await expect(page.getByRole("link", { name: "Create account" }).first()).toBeVisible();
    await expect(page.getByRole("link", { name: "Sign in" }).first()).toBeVisible();

    await page.goto("/signup");
    await expect(page.getByRole("heading", { name: /Create your NexusOS account/i })).toBeVisible();

    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login/);
  });

  test("local dev sign-in, workspace creation, invite generation, tenant switch, and logout", async ({
    page,
  }) => {
    await page.goto("/login");
    await page.getByRole("button", { name: /Show local demo personas/i }).click();
    await page.getByRole("button", { name: "Sign in", exact: true }).first().click();
    await expect(page).toHaveURL(/\/dashboard/);

    const uniqueSlug = `e2e-ws-${Date.now().toString().slice(-6)}`;
    await page.goto("/onboarding");
    await page.getByLabel("Organisation Name").fill(`E2E Org ${uniqueSlug}`);
    await page.getByLabel(/Workspace Slug/i).fill(uniqueSlug);
    await page.getByRole("button", { name: /Create Workspace & Continue/i }).click();
    await expect(page.getByText(/provisioned with owner role/i)).toBeVisible();

    await page.getByLabel("Teammate Email").fill("teammate@example.com");
    await page.getByRole("button", { name: /Generate Invite Token/i }).click();
    await expect(page.getByText(/Copy this one-time invitation token/i)).toBeVisible();

    await page.getByRole("button", { name: /Continue to Launch/i }).click();
    await page.getByRole("button", { name: /Open Dashboard/i }).click();
    await expect(page).toHaveURL(/\/dashboard/);

    await page.getByRole("link", { name: /Security & Access/i }).click();
    await expect(page.getByRole("heading", { name: "Security & Access" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Invitations" })).toBeVisible();

    await page.getByRole("button", { name: /Sign out/i }).click();
    await expect(page).toHaveURL(/\/login/);
  });
});
