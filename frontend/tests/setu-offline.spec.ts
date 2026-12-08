import { expect, test } from "@playwright/test";
import { backend, protectedCategory, responseFor } from "./qa-fixtures";

test("production Setu retains its own offline page and recovers a device-only draft", async ({ page, context, request }) => {
  test.skip(process.env.NIVARAN_QA_PRODUCTION !== "1", "Requires a production build and service worker.");
  const protectedId = await protectedCategory(request);
  const description = "Synthetic offline pipeline report to recover after reconnecting.";
  let posts = 0;
  page.on("request", req => {
    if (req.method() === "POST" && req.url().startsWith(backend + "/api/grievances")) posts++;
  });

  await page.goto("/citizen");
  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
  await page.reload();
  await expect(page.locator("#complaint-category")).toBeVisible();
  await page.goto("/setu");
  await expect(page.getByRole("status").filter({ hasText: "Device online" })).toBeVisible();
  await page.goto("/citizen");

  await context.setOffline(true);
  await page.reload();
  await expect(page.getByText("You are offline. You can save eligible drafts here.")).toBeVisible();
  await page.locator("#complaint-description").fill(description);
  await page.locator("#complaint-location").fill("Bhokar");
  await page.locator("#complaint-category").selectOption(protectedId);
  const save = page.getByRole("button", { name: "Save on this device" });
  await expect(save).toBeDisabled();
  await expect(page.getByText("No saved drafts on this device.")).toBeVisible();
  await page.locator("#complaint-category").selectOption("C003");
  await save.click();
  await expect(page.getByText("Draft saved on this device. Submission is still pending.")).toBeVisible();
  expect(posts).toBe(0);

  const setuResponse = await page.goto("/setu");
  expect(setuResponse?.fromServiceWorker()).toBe(true);
  await expect(page.getByRole("heading", { name: "Save now. Review when connected." })).toBeVisible();
  const status = page.getByRole("status").filter({ hasText: "Device offline" });
  await expect(status).toContainText(/Drafts on this device.*1/);

  await page.goto("/citizen");
  await page.getByRole("button", { name: "Resume draft" }).click();
  await expect(page.locator("#complaint-description")).toHaveValue(description);
  await expect(page.locator("#complaint-location")).toHaveValue("Bhokar");
  await expect(page.locator("#complaint-category")).toHaveValue("C003");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  const prepare = page.getByRole("button", { name: "Save draft and continue" });
  await expect(prepare).toBeDisabled();
  await context.setOffline(false);
  await expect(prepare).toBeEnabled();
  expect(posts).toBe(0);

  const drafted = responseFor(page, "/api/grievances", "POST");
  await prepare.click();
  const response = await drafted;
  expect(response.status()).toBe(201);
  expect((await response.json()).status).toBe("DRAFT");
  await expect(page.getByRole("button", { name: "Confirm and submit" })).toBeDisabled();
  expect(posts).toBe(1);
});
