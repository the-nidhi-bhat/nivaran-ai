import { expect, test } from "@playwright/test";
import { adminKey, createCase, responseFor } from "./qa-fixtures";

test("the mobile language control remains operable and correctly named across locales", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Skip to content" });
  await expect(skip).toBeFocused();
  await expect(skip).toHaveCSS("outline-style", "solid");
  await page.keyboard.press("Enter");
  await expect(page.locator("#service-content")).toBeFocused();
  await page.keyboard.press("Tab");
  expect(await page.evaluate(() => Boolean(document.activeElement?.closest("main")))).toBe(true);
  await expect(page.locator("html")).toHaveCSS("scroll-behavior", "auto");

  const menu = page.locator(".service-menu");
  await menu.focus();
  await page.keyboard.press("Enter");
  await expect(menu).toHaveAttribute("aria-expanded", "true");
  const report = page.locator("#public-navigation").getByRole("link", { name: "Report" });
  await page.keyboard.press("Tab");
  await expect(page.locator("#public-navigation").getByRole("link", { name: "Home", exact: true })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(report).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/citizen$/);
  await expect(menu).toHaveAttribute("aria-expanded", "false");

  const fields = ["#complaint-description", "#complaint-category", "#complaint-location"];
  for (const field of fields) {
    expect(await page.locator(field).evaluate(element => (element as HTMLInputElement).labels?.length)).toBe(1);
  }
  await page.locator(fields[0]).fill("Synthetic complaint detail for the language selector.");
  await page.locator(fields[2]).fill("Bhokar");
  await page.getByRole("combobox", { name: "Choose language" }).selectOption("hi");
  await expect(page.locator("html")).toHaveAttribute("lang", "hi");
  await page.getByRole("combobox", { name: "\u092d\u093e\u0937\u093e \u091a\u0941\u0928\u0947\u0902" }).selectOption("mr");
  await expect(page.locator("html")).toHaveAttribute("lang", "mr");
  const marathi = page.getByRole("combobox", { name: "\u092d\u093e\u0937\u093e \u0928\u093f\u0935\u0921\u093e" });
  await expect(marathi).toBeVisible();
  expect((await marathi.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  await expect(page.locator(fields[0])).toHaveValue("Synthetic complaint detail for the language selector.");
  await expect(page.locator(fields[2])).toHaveValue("Bhokar");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await marathi.selectOption("en");
  await page.getByRole("button", { name: "Easy Mode" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-easy", "true");
  await expect(page.locator("html")).toHaveCSS("font-size", "18px");
  await expect(page.locator(fields[0])).toHaveValue("Synthetic complaint detail for the language selector.");
});

test("populated audit event identifiers have readable text contrast", async ({ page, request }) => {
  test.skip(!adminKey, "Set the isolated QA officer key.");
  const fixture = await createCase(request, "C003", "Synthetic long complaint: " + "UnbrokenPipelineDescription".repeat(28));
  await page.setViewportSize({ width: 320, height: 800 });
  await page.goto("/officer");
  await page.getByPlaceholder("NIVARAN_DEMO_ADMIN_KEY").fill(adminKey!);
  const auditResponse = responseFor(page, "/api/officer/audit");
  await page.getByRole("button", { name: "Load dashboard" }).click();
  expect((await auditResponse).status()).toBe(200);
  const audit = page.locator("#audit");
  await audit.getByRole("searchbox").fill(fixture.grievance_id);
  const eventId = audit.locator(".audit-event-id").first();
  await expect(eventId).toBeVisible();
  const contrast = await eventId.evaluate(element => {
    const luminance = (color: string) => {
      const rgb = color.match(/\d+(?:\.\d+)?/g)?.slice(0, 3).map(value => Number(value) / 255);
      if (!rgb || rgb.length !== 3) throw new Error("Expected a computed RGB color");
      const [r, g, b] = rgb.map(channel => channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4);
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const card = element.closest(".audit-event");
    if (!card) throw new Error("Expected the audit card background");
    const values = [luminance(getComputedStyle(element).color), luminance(getComputedStyle(card).backgroundColor)];
    return (Math.max(...values) + 0.05) / (Math.min(...values) + 0.05);
  });
  expect(contrast).toBeGreaterThanOrEqual(4.5);
  const queue = page.locator("#queue");
  await queue.getByRole("button").filter({ hasText: fixture.grievance_id }).click();
  const detail = page.locator("#case-detail");
  await expect(detail).toContainText(fixture.grievance_id);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
});
