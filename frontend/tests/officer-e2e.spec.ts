import { randomUUID } from "node:crypto";
import { test, expect, type Page } from "@playwright/test";

const ADMIN_KEY = process.env.NIVARAN_DEMO_ADMIN_KEY;
const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8002";

async function clickAndWait(page: Page, method: "GET" | "POST", path: string, click: () => Promise<void>) {
  const [response] = await Promise.all([
    page.waitForResponse(res => res.url() === BACKEND + path && res.request().method() === method),
    click(),
  ]);
  return response;
}

async function loadDashboard(page: Page, key: string) {
  await page.getByPlaceholder("NIVARAN_DEMO_ADMIN_KEY").fill(key);
  return clickAndWait(page, "GET", "/api/officer/queue", () =>
    page.getByRole("button", { name: "Load dashboard" }).click());
}

test.describe("NIVARAN Officer Command Center - Browser Integration", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/officer");
    await page.waitForLoadState("networkidle");
  });

  test("officer page loads with demo key input", async ({ page }) => {
    await expect(page.locator("h1")).toContainText("Officer workspace");
    await expect(
      page.locator('input[placeholder="NIVARAN_DEMO_ADMIN_KEY"]')
    ).toBeVisible();
  });

  test("officer dashboard loads with valid key", async ({ page }) => {
    test.skip(!ADMIN_KEY, "Set NIVARAN_DEMO_ADMIN_KEY to run this authenticated scenario.");
    const queue = await loadDashboard(page, ADMIN_KEY!);
    expect(queue.status()).toBe(200);
    await expect(page.locator("#overview")).toBeVisible();
  });

  test("officer dashboard rejects invalid key", async ({ page }) => {
    const queue = await loadDashboard(page, "wrong-key");
    expect(queue.status()).toBe(403);
    await expect(page.locator("#work-orders").getByText("Access denied (403).")).toBeVisible();
  });

  test("full routine workflow end-to-end", async ({ page, request }) => {
    test.skip(!ADMIN_KEY, "Set NIVARAN_DEMO_ADMIN_KEY to run this authenticated scenario.");
    const draftRes = await request.post(`${BACKEND}/api/grievances`, {
      data: { description: "Water supply pipe leaking for days in our street.", category_id: "C003", broad_location: "Bhokar" },
    });
    expect(draftRes.ok()).toBeTruthy();
    const draft = await draftRes.json();
    expect(draft.grievance_id).toMatch(/^NIV-/);
    expect(draft.status).toBe("DRAFT");
    const grievanceId = draft.grievance_id;
    const citizenToken = draft.citizen_token;

    const confirmRes = await request.post(`${BACKEND}/api/grievances/${grievanceId}/confirm`, { data: { citizen_token: citizenToken } });
    expect(confirmRes.ok()).toBeTruthy();
    const confirm = await confirmRes.json();
    expect(confirm.status).toBe("ASSIGNED");

    const prematureFeedback = await request.post(`${BACKEND}/api/grievances/${grievanceId}/feedback`, {
      data: { citizen_token: citizenToken, fixed: true },
    });
    expect(prematureFeedback.status()).toBe(200);
    expect(await prematureFeedback.json()).toMatchObject({ status: "ASSIGNED", auto_closed: false });

    const queueResponse = await loadDashboard(page, ADMIN_KEY!);
    expect(queueResponse.status()).toBe(200);
    const queue = await queueResponse.json();
    const order = queue.work_orders.find((item: { grievance_id: string }) => item.grievance_id === grievanceId);
    expect(order).toMatchObject({ work_order_id: expect.any(String), state: "CREATED" });

    await expect(page.locator("#queue").getByText(grievanceId, { exact: true })).toBeVisible();
    const workOrders = page.locator("#work-orders");
    const orderRow = workOrders.getByRole("button").filter({ hasText: grievanceId });
    await orderRow.click();
    await expect(workOrders.getByLabel("Selected work order ID")).toHaveValue(order.work_order_id);
    await workOrders.getByLabel("Completion note", { exact: false })
      .fill("Replaced leaking pipe segment and tested pressure.");
    const officerRes = await clickAndWait(page, "POST", `/api/officer/work-orders/${order.work_order_id}/complete`, () =>
      workOrders.getByRole("button", { name: "Record officer completion claim" }).click());
    expect(officerRes.status()).toBe(200);
    expect(await officerRes.json()).toMatchObject({
      work_order_id: order.work_order_id,
      status: "COMPLETED",
      grievance_status: "AWAITING_CITIZEN",
    });
    await expect(orderRow.getByText("Assertion recorded")).toBeVisible();

    const disputeRes = await request.post(`${BACKEND}/api/grievances/${grievanceId}/feedback`, { data: { citizen_token: citizenToken, fixed: false, note: "Still leaking." } });
    expect(disputeRes.ok()).toBeTruthy();
    const dispute = await disputeRes.json();
    expect(dispute.status).toBe("REOPENED");

    const trackRes = await request.get(`${BACKEND}/api/grievances/${grievanceId}`, { headers: { "X-Citizen-Token": citizenToken } });
    expect(trackRes.ok()).toBeTruthy();
    const track = await trackRes.json();
    expect(track.status).toBe("REOPENED");

    expect(track.audit).toEqual(expect.arrayContaining([
      expect.objectContaining({ action: "WORK_COMPLETED" }),
      expect.objectContaining({ action: "DISPUTE" }),
    ]));
    const updatedQueue = await request.get(`${BACKEND}/api/officer/queue`, {
      headers: { Authorization: `Bearer ${ADMIN_KEY!}` },
    });
    expect(updatedQueue.status()).toBe(200);
    expect((await updatedQueue.json()).work_orders).toEqual(expect.arrayContaining([
      expect.objectContaining({ work_order_id: order.work_order_id, state: "COMPLETED", officer_verified: 1 }),
    ]));
  });

  test("sensitive case routes to human review", async ({ page, request }) => {
    const draftRes = await request.post(`${BACKEND}/api/grievances`, { data: { description: "Streetlight exposed wires near playground.", category_id: "C017", broad_location: "Bhokar" } });
    expect(draftRes.ok()).toBeTruthy();
    const draft = await draftRes.json();
    const confirmRes = await request.post(`${BACKEND}/api/grievances/${draft.grievance_id}/confirm`, { data: { citizen_token: draft.citizen_token } });
    expect(confirmRes.ok()).toBeTruthy();
    const confirm = await confirmRes.json();
    expect(confirm.status).toBe("HUMAN_REVIEW");
  });

  test("incident evidence card creates and adds member", async ({ page, request }) => {
    test.skip(!ADMIN_KEY, "Set NIVARAN_DEMO_ADMIN_KEY to run this authenticated scenario.");
    const draftRes = await request.post(`${BACKEND}/api/grievances`, { data: { description: "Water supply issue in Bhokar area.", category_id: "C003", broad_location: "Bhokar" } });
    expect(draftRes.ok()).toBeTruthy();
    const draft = await draftRes.json();
    const grievanceId = draft.grievance_id;

    const confirm = await request.post(`${BACKEND}/api/grievances/${grievanceId}/confirm`, {
      data: { citizen_token: draft.citizen_token },
    });
    expect(confirm.status()).toBe(200);
    expect((await confirm.json()).status).toBe("ASSIGNED");

    expect((await loadDashboard(page, ADMIN_KEY!)).status()).toBe(200);
    const incident = page.getByRole("region", { name: "Incident Evidence Card" });
    const reference = `INC-E2E-${randomUUID()}`;
    const rationale = "Multiple water supply complaints in Bhokar area.";
    await incident.getByLabel("New incident group ID").fill(reference);
    await incident.getByLabel("Grouping rationale").fill(rationale);
    const created = await clickAndWait(page, "POST", "/api/incident-groups", () =>
      incident.getByRole("button", { name: "Create incident group" }).click());
    expect(created.status()).toBe(201);
    expect(await created.json()).toMatchObject({ incident_id: reference, status: "OPEN", rationale });
    await expect(incident.getByText(`Incident ${reference}`, { exact: true })).toBeVisible();

    await incident.getByLabel("Add grievance to this incident").fill(grievanceId);
    const added = await clickAndWait(page, "POST", "/api/incident-members", () =>
      incident.getByRole("button", { name: "Add grievance", exact: true }).click());
    expect(added.status()).toBe(201);
    expect(await added.json()).toMatchObject({ incident_id: reference, grievance_id: grievanceId, added: true });
    const member = incident.getByRole("listitem").filter({ hasText: grievanceId });
    await expect(member).toBeVisible();
    await expect(member).toContainText("ASSIGNED");
  });

  test("notification outbox create and refresh", async ({ page, request }) => {
    test.skip(!ADMIN_KEY, "Set NIVARAN_DEMO_ADMIN_KEY to run this authenticated scenario.");
    const draftRes = await request.post(`${BACKEND}/api/grievances`, { data: { description: "Test grievance for notification.", category_id: "C003", broad_location: "Bhokar" } });
    expect(draftRes.ok()).toBeTruthy();
    const draft = await draftRes.json();
    const grievanceId = draft.grievance_id;

    expect((await loadDashboard(page, ADMIN_KEY!)).status()).toBe(200);
    await page.getByRole("link", { name: "Notification Outbox" }).click();
    const outbox = page.getByRole("region", { name: "Notification Outbox" });
    await outbox.getByLabel("Grievance reference").fill(grievanceId);
    const created = await clickAndWait(page, "POST", "/api/notifications", () =>
      outbox.getByRole("button", { name: "Record notification" }).click());
    expect(created.status()).toBe(201);
    const notification = await created.json();
    expect(notification).toMatchObject({
      notification_id: expect.stringMatching(/^NOTIF-/),
      grievance_id: grievanceId,
      channel: "in_app",
      state: "pending",
    });

    const refresh = outbox.getByRole("button", { name: "Refresh", exact: true });
    await expect(refresh).toBeEnabled();
    const refreshed = await clickAndWait(page, "GET", "/api/notifications", () => refresh.click());
    expect(refreshed.status()).toBe(200);
    expect((await refreshed.json()).notifications).toContainEqual(expect.objectContaining({
      notification_id: notification.notification_id,
      grievance_id: grievanceId,
      channel: "in_app",
      state: "pending",
    }));
    const row = outbox.getByRole("listitem").filter({ hasText: notification.notification_id });
    await expect(row).toContainText(grievanceId);
    await expect(row).toContainText("Backend status \u00b7 pending");
  });

  test("clear_dispute is blocked/disabled", async ({ page, request }) => {
    test.skip(!ADMIN_KEY, "Set NIVARAN_DEMO_ADMIN_KEY to run this authenticated scenario.");
    const draftResponse = await request.post(`${BACKEND}/api/grievances`, {
      data: { description: "Streetlight exposed wires near playground.", category_id: "C017", broad_location: "Bhokar" },
    });
    expect(draftResponse.status()).toBe(201);
    const { grievance_id, citizen_token } = await draftResponse.json();
    const confirmed = await request.post(`${BACKEND}/api/grievances/${grievance_id}/confirm`, {
      data: { citizen_token },
    });
    expect(confirmed.status()).toBe(200);
    expect((await confirmed.json()).status).toBe("HUMAN_REVIEW");
    expect((await loadDashboard(page, ADMIN_KEY!)).status()).toBe(200);

    const review = page.locator("#human-review");
    await review.getByRole("button").filter({ hasText: grievance_id }).click();
    await expect(review.getByRole("button", { name: /Clear dispute.*unavailable/ })).toBeDisabled();
  });

  test("unauthorized access to officer endpoints", async ({ page, request }) => {
    const res = await request.get(`${BACKEND}/api/officer/queue`);
    expect(res.status()).toBe(403);
    const res2 = await request.get(`${BACKEND}/api/officer/audit`);
    expect(res2.status()).toBe(403);
  });

  test("language switching preserves form data", async ({ page }) => {
    await page.goto("/citizen");
    await page.waitForLoadState("networkidle");
    await page.fill('#complaint-description', "Test complaint text in English.");
    await page.fill('#complaint-location', "TestLocation");
    await page.selectOption('select[aria-label="Choose language"]', "hi");
    await page.waitForLoadState("networkidle");
    await expect(page.locator("#complaint-description")).toHaveValue("Test complaint text in English.");
    await expect(page.locator("#complaint-location")).toHaveValue("TestLocation");
  });

  test("Easy Mode is accessible", async ({ page }) => {
    await page.goto("/citizen");
    await page.waitForLoadState("networkidle");
    await page.click('button:has-text("Easy Mode")');
    await page.waitForLoadState("networkidle");
    await expect(page.locator('.easy-mode, [data-easy-mode="true"], [aria-pressed="true"]')).toBeVisible();
  });
});
