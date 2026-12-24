import { expect, test } from "@playwright/test";

test("activity graph renders, filters, opens evidence, and exposes exports", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "Who contributed what, and when" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Meeting activity graph" })).toBeVisible();
  await expect(page.getByText("People")).toBeVisible();
  await expect(page.getByText("◆ Commitment", { exact: true })).toBeVisible();

  const personFilter = page.locator(".activity-graph-controls label", { hasText: "Person" }).locator("select");
  await personFilter.selectOption({ label: "Anna" });
  await expect(page.locator(".activity-graph-person").filter({ hasText: "Anna" })).toBeVisible();

  const dateFilter = page.locator(".activity-graph-controls label", { hasText: "Date range" }).locator("select");
  await dateFilter.selectOption("last_30");
  await expect(dateFilter).toHaveValue("last_30");

  await page.locator(".activity-graph-dot").first().click();
  await expect(page.locator(".activity-item-card.pinned")).toBeVisible();
  await expect(page.getByText("Evidence", { exact: true })).toBeVisible();

  await expect(page.getByRole("button", { name: "Export Markdown" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Export JSON" })).toBeVisible();
});
