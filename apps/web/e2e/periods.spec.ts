import { expect, test } from "@playwright/test";
import { apiAs, open, signUp } from "./helpers";

test("the dashboard follows the start day, and takes a custom range", async ({ page, request }) => {
	test.setTimeout(60_000);
	const email = await signUp(page);
	const api = await apiAs(request, email);
	await api.account("Wallet", "5000");

	await open(page, "/settings");
	await page.getByRole("button", { name: "Change", exact: true }).click();
	await page.getByRole("combobox", { name: "A period starts on day" }).click();
	await page.getByRole("option", { name: "25", exact: true }).click();
	await page.getByRole("button", { name: "Save" }).click();
	await expect(page.getByText("Periods start on day 25.", { exact: false })).toBeVisible();

	await open(page, "/dashboard?on=2026-01-10");
	const picker = page.getByRole("button", { name: /25 Dec – 24 Jan/ });
	await expect(picker).toBeVisible();
	await page.getByRole("button", { name: "Previous period" }).click();
	await expect(page.getByRole("button", { name: /25 Nov – 24 Dec/ })).toBeVisible();

	await page.getByRole("button", { name: /25 Nov – 24 Dec/ }).click();
	const dialog = page.getByRole("dialog", { name: "Custom range" });
	await dialog.getByLabel("From").fill("2026-02-01");
	await dialog.getByLabel("To").fill("2026-02-10");
	await expect(page).toHaveURL(/from=2026-02-01&to=2026-02-10/);
	await page.keyboard.press("Escape");
	await expect(page.getByRole("button", { name: /1 Feb 2026 – 10 Feb 2026/ })).toBeVisible();
	await page.getByRole("button", { name: "Current period" }).click();
	await expect(page.getByRole("button", { name: "Previous period" })).toBeVisible();

	// the other screens use the same periods
	await open(page, "/categories?on=2026-01-10");
	await expect(page.getByText("25 Dec – 24 Jan", { exact: true })).toBeVisible();
	await open(page, "/trends?months=6");
	await expect(page.getByRole("heading", { name: "Trends" })).toBeVisible();
	await open(page, "/compare");
	await expect(page.getByText(/Now: .* · Before: /)).toContainText("25 ");
});
