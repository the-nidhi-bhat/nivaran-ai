import { expect, test } from "@playwright/test";
import type { DraftResponse } from "../lib/api";
import { adminHeaders, adminKey, backend, casePath, createCase, getQueue, protectedCategory, responseFor } from "./qa-fixtures";

test("citizen validates, edits and explicitly confirms one persisted draft through recoverable failures", async ({ page, request }) => {
  const description = page.locator("#complaint-description");
  const category = page.locator("#complaint-category");
  const locality = page.locator("#complaint-location");
  const alert = page.getByRole("main").getByRole("alert");
  const proceed = page.getByRole("button", { name: "Continue", exact: true });
  const prepare = page.getByRole("button", { name: "Save draft and continue" });
  const revised = "The water supply pipe is leaking beside the public road.";
  const draftPosts: string[] = [];
  page.on("request", req => {
    if (req.method() === "POST" && req.url().startsWith(backend + "/api/grievances")) {
      draftPosts.push(new URL(req.url()).pathname);
    }
  });

  await page.goto("/citizen");
  await expect(category).toHaveValue("");
  await proceed.click();
  await expect(alert).toContainText("at least 12 characters");
  await expect(description).toBeFocused();
  await description.fill("The water supply pipe is leaking.");
  await proceed.click();
  await expect(alert).toContainText("Choose one to continue");
  await expect(category).toBeFocused();
  await category.selectOption("C003");
  await proceed.click();
  await expect(alert).toContainText("at least 2 characters");
  await expect(locality).toBeFocused();
  await locality.fill("Bhokar");
  await proceed.click();
  await page.getByRole("button", { name: "Edit details" }).click();
  await expect(description).toHaveValue("The water supply pipe is leaking.");
  await expect(category).toHaveValue("C003");
  await expect(locality).toHaveValue("Bhokar");
  await description.fill(revised);
  await proceed.click();
  expect(draftPosts).toEqual([]);

  // Abort one attempt before it reaches the server.
  await page.route(backend + "/api/grievances", route => route.abort(), { times: 1 });
  await prepare.click();
  await expect(alert).toContainText("Check your connection");
  await expect(page.getByText(revised, { exact: true })).toBeVisible();
  await expect(page.getByText("Bhokar", { exact: true })).toBeVisible();

  const drafted = responseFor(page, "/api/grievances", "POST");
  await prepare.click();
  const draftResponse = await drafted;
  expect(draftResponse.status()).toBe(201);
  const draft = await draftResponse.json() as DraftResponse;
  expect(draft.grievance_id).toMatch(/^NIV-[A-F0-9]{10}$/);
  expect(draft.status).toBe("DRAFT");
  const consent = page.getByRole("checkbox", { name: /I checked the details/ });
  const submit = page.getByRole("button", { name: "Confirm and submit" });
  await expect(consent).not.toBeChecked();
  await expect(submit).toBeDisabled();
  await expect(page.getByText("Private tracking token", { exact: true })).toHaveCount(0);

  const path = casePath(draft);
  const trackingHeaders = { "X-Citizen-Token": draft.citizen_token };
  const persisted = await request.get(backend + path, { headers: trackingHeaders });
  expect(persisted.status()).toBe(200);
  expect(await persisted.json()).toMatchObject({ status: "DRAFT", description_redacted: revised, broad_location: "Bhokar" });

  // Commit the real confirmation, then simulate its response being lost.
  let committedStatus: number | undefined;
  await page.route(backend + path + "/confirm", async route => {
    const committed = await route.fetch();
    committedStatus = committed.status();
    await route.abort();
  }, { times: 1 });
  await consent.check();
  await submit.evaluate(button => {
    (button as HTMLButtonElement).click();
    (button as HTMLButtonElement).click();
  });
  await expect(alert).toContainText("Check your connection");
  expect(committedStatus).toBe(200);
  await expect(consent).toBeChecked();
  await expect(page.getByText(revised, { exact: true })).toBeVisible();
  expect(draftPosts).toEqual(["/api/grievances", "/api/grievances", path + "/confirm"]);

  const conflict = responseFor(page, path + "/confirm", "POST");
  await page.getByRole("button", { name: "Retry confirmation" }).click();
  let receipt: { heading: string; reference: string; token: string } | undefined;
  let retryStatus: number | undefined;
  let credentialInUrl = false;
  try {
    retryStatus = (await conflict).status();
    await page.waitForFunction(() => !!document.querySelector("dd code")?.textContent);
    receipt = await page.evaluate(() => ({
      heading: document.querySelector("h1")?.textContent ?? "",
      reference: document.querySelector("dd strong")?.textContent ?? "",
      token: document.querySelector("dd code")?.textContent ?? "",
    }));
    credentialInUrl = page.url().includes(draft.citizen_token);
  } finally {
    // Remove the receipt before Playwright can capture an error snapshot.
    await page.close();
  }
  expect(retryStatus).toBe(409);
  expect(receipt?.heading).toBe("Complaint submitted");
  expect(receipt?.reference).toBe(draft.grievance_id);
  expect(receipt?.token === draft.citizen_token, "Receipt matches the private backend credential").toBe(true);
  expect(credentialInUrl).toBe(false);

  const lookup = await request.get(backend + path, { headers: trackingHeaders });
  expect(lookup.status()).toBe(200);
  const record = await lookup.json();
  expect(record.status).toBe("ASSIGNED");
  expect(record.audit.filter((event: { action: string }) => event.action === "ASSIGN_OR_ESCALATE")).toHaveLength(1);
});

test("citizen blocks device saving for a protected Category Master entry", async ({ page, request }) => {
  const category = await protectedCategory(request);
  await page.goto("/citizen");
  await page.locator("#complaint-description").fill("Synthetic protected complaint for device-storage QA.");
  await page.locator("#complaint-location").fill("Bhokar");
  await page.locator("#complaint-category").selectOption(category);
  await expect(page.getByRole("button", { name: "Save on this device" })).toBeDisabled();
  await expect(page.getByText("This category needs private handling.", { exact: false })).toBeVisible();
  await page.reload();
  await expect(page.getByText("No saved drafts on this device.")).toBeVisible();
});

for (const fixed of [true, false]) {
  test(`citizen tracking records ${fixed ? "confirmed closure" : "a reopening dispute"} after review`, async ({ page, request }) => {
    test.skip(!adminKey, "Set NIVARAN_DEMO_ADMIN_KEY for a real work-order fixture.");
    const draft = await createCase(request, "C003", "The water supply pipe has been leaking since yesterday.");
    expect(draft.status).toBe("ASSIGNED");
    const path = casePath(draft);
    const lookup = page.getByRole("button", { name: "Track my complaint" });
    const token = page.getByLabel("Private tracking token");
    await page.goto("/track");
    await page.getByLabel("Grievance reference").fill(draft.grievance_id);
    if (fixed) {
      await token.fill("invalid-qa-credential");
      const denied = responseFor(page, path);
      await lookup.click();
      expect((await denied).status()).toBe(403);
      await expect(page.getByRole("main").getByRole("alert")).toContainText("Check both the grievance reference");
      await expect(page.getByRole("heading", { name: draft.grievance_id })).toHaveCount(0);
    }
    await token.fill(draft.citizen_token);
    await lookup.click();
    const current = page.locator('[aria-current="step"]');
    await expect(current).toContainText("Assigned");
    const confirm = page.getByRole("button", { name: "Yes, my problem is fixed" });
    await expect(confirm).toHaveCount(0);

    const order = (await getQueue(request)).work_orders.find(row => row.grievance_id === draft.grievance_id);
    if (!order) throw new Error("The assigned grievance has no work order");
    const completion = await request.post(backend + `/api/officer/work-orders/${order.work_order_id}/complete`, {
      headers: adminHeaders(), data: { completion_note: "Replaced pipe and tested the water pressure." },
    });
    expect(completion.status()).toBe(200);
    await lookup.click();
    await expect(current).toContainText("Awaiting your verdict");
    const timeline = page.getByRole("complementary").filter({ has: page.getByRole("heading", { name: "Your complaint timeline" }) });
    await expect(timeline.getByText("Officer reported completion", { exact: true })).toBeVisible();
    const verdict = fixed ? confirm : page.getByRole("button", { name: "No, my problem is still unresolved" });
    await verdict.click();
    await expect(current).toContainText("Awaiting your verdict");
    await page.getByRole("button", { name: "Cancel", exact: true }).click();
    await expect(page.getByRole("button", { name: "Confirm my response" })).toHaveCount(0);
    await verdict.click();
    const recorded = responseFor(page, path + "/feedback", "POST");
    await page.getByRole("button", { name: "Confirm my response" }).click();
    expect((await recorded).status()).toBe(200);
    await expect(current).toContainText(fixed ? "Closed" : "Reopened");

    const persisted = await request.get(backend + path, { headers: { "X-Citizen-Token": draft.citizen_token } });
    expect(persisted.status()).toBe(200);
    const record = await persisted.json();
    expect(record.status).toBe(fixed ? "CLOSED" : "REOPENED");
    expect(record.audit.map((event: { action: string }) => event.action)).toEqual([
      "DRAFT_CREATED", "POLICY_GATE", "ASSIGN_OR_ESCALATE", "WORK_COMPLETED", fixed ? "AUTO_CLOSE" : "DISPUTE",
    ]);
    await expect(timeline.locator("li").filter({ has: page.locator("time") }).locator("strong")).toHaveText([
      "Draft created", "Category policy evaluated", "Routing decision recorded", "Officer reported completion",
      fixed ? "Closure permitted" : "Citizen disputed resolution",
    ]);
    expect(await timeline.locator("time").evaluateAll(elements => elements.map(el => el.getAttribute("datetime"))))
      .toEqual(record.audit.map((event: { created_at: string }) => event.created_at));
  });
}
