import { expect, test } from "@playwright/test";

const EMAIL = process.env.E2E_EMAIL ?? "dev@example.com";
const PASS = process.env.E2E_PASS ?? "devpass123";

test("login lands on the dashboard and can open Projects", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel(/email/i).fill(EMAIL);
  await page.getByLabel(/password/i).fill(PASS);
  await page.getByRole("button", { name: /sign in/i }).click();

  await expect(page).toHaveURL(/dashboard/);

  await page.getByRole("link", { name: /projects/i }).click();
  await expect(page).toHaveURL(/projects/);
});

test("an anonymous visitor is redirected to /login", async ({ page }) => {
  await page.context().clearCookies();
  await page.addInitScript(() => localStorage.clear());
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/login/);
});
