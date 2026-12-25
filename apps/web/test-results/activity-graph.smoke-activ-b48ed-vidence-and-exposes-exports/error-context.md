# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: activity-graph.smoke.spec.ts >> activity graph renders, filters, opens evidence, and exposes exports
- Location: tests/activity-graph.smoke.spec.ts:3:1

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: getByRole('heading', { name: 'Who contributed what, and when' })
Expected: visible
Timeout: 5000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" getByRole('heading', { name: 'Who contributed what, and when' }) with timeout 5000ms
  - waiting for getByRole('heading', { name: 'Who contributed what, and when' })

```

```yaml
- main:
  - alert:
    - paragraph: Unable to load demo meeting (502)
    - button "Try again"
```

# Test source

```ts
  1  | import { expect, test } from "@playwright/test";
  2  | 
  3  | test("activity graph renders, filters, opens evidence, and exposes exports", async ({ page }) => {
  4  |   await page.goto("/");
  5  | 
> 6  |   await expect(page.getByRole("heading", { name: "Who contributed what, and when" })).toBeVisible();
     |                                                                                       ^ Error: expect(locator).toBeVisible() failed
  7  |   await expect(page.getByRole("region", { name: "Meeting activity graph" })).toBeVisible();
  8  |   await expect(page.getByText("People")).toBeVisible();
  9  |   await expect(page.getByText("◆ Commitment", { exact: true })).toBeVisible();
  10 | 
  11 |   const personFilter = page.locator(".activity-graph-controls label", { hasText: "Person" }).locator("select");
  12 |   await personFilter.selectOption({ label: "Anna" });
  13 |   await expect(page.locator(".activity-graph-person").filter({ hasText: "Anna" })).toBeVisible();
  14 | 
  15 |   const dateFilter = page.locator(".activity-graph-controls label", { hasText: "Date range" }).locator("select");
  16 |   await dateFilter.selectOption("last_30");
  17 |   await expect(dateFilter).toHaveValue("last_30");
  18 | 
  19 |   await page.locator(".activity-graph-dot").first().click();
  20 |   await expect(page.locator(".activity-item-card.pinned")).toBeVisible();
  21 |   await expect(page.getByText("Evidence", { exact: true })).toBeVisible();
  22 | 
  23 |   await expect(page.getByRole("button", { name: "Export Markdown" })).toBeVisible();
  24 |   await expect(page.getByRole("button", { name: "Export JSON" })).toBeVisible();
  25 | });
  26 | 
```