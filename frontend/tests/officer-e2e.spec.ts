import { test, expect } from "@playwright/test";

const ADMIN_KEY = "a-long-local-demo-key";
const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8002";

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
    await page.fill('input[placeholder="NIVARAN_DEMO_ADMIN_KEY"]', ADMIN_KEY);
    await page.click("button:has-text(\"Load dashboard\")");
    await page.waitForLoadState("networkidle");
    await expect(page.locator("#overview")).toBeVisible();
  });

  test("officer dashboard rejects invalid key", async ({ page }) => {
    await page.fill('input[placeholder="NIVARAN_DEMO_ADMIN_KEY"]', "wrong-key");
    await page.click("button:has-text(\"Load dashboard\")");
    await page.waitForTimeout(1000);
    await expect(page.locator(".notice")).toBeVisible();
  });

  test("full routine workflow end-to-end", async ({ page, request }) => {
    // Step 1: Citizen creates draft via API
    const draftRes = await request.post(`${BACKEND}/api/grievances`, {
      data: {
        description:
          "Water supply pipe leaking for days in our street.",
        category_id: "C003",
        broad_location: "Bhokar",
      },
    });
    expect(draftRes.ok()).toBeTruthy();
    const draft = await draftRes.json();
    expect(draft.grievance_id).toMatch(/^NIV-/);
    expect(draft.status).toBe("DRAFT");
    const grievanceId = draft.grievance_id;
    const citizenToken = draft.citizen_token;

    // Step 2: Citizen confirms draft
    const confirmRes = await request.post(
      `${BACKEND}/api/grievances/${grievanceId}/confirm`,
      { data: { citizen_token: citizenToken } }
    );
    expect(confirmRes.ok()).toBeTruthy();
    const confirm = await confirmRes.json();
    expect(["ASSIGNED", "HUMAN_REVIEW"]).toContain(confirm.status);

    // Step 3: Officer loads dashboard
    await page.goto("/officer");
    await page.fill('input[placeholder="NIVARAN_DEMO_ADMIN_KEY"]', ADMIN_KEY);
    await page.click("button:has-text(\"Load dashboard\")");
    await page.waitForLoadState("networkidle");
    await expect(page.locator("#queue")).toBeVisible();

    // Step 4: Officer completes work order
    const orderRow = page.locator(".o-order-row").first();
    await expect(orderRow).toBeVisible();
    await orderRow.click();
    await page.fill(
      'textarea[placeholder="Describe what an authorized officer claims was done."]',
      "Replaced leaking pipe segment and tested pressure."
    );
    await page.click("button:has-text(\"Record officer completion claim\")");
    await page.waitForLoadState("networkidle");
    await expect(page.locator(".notice")).toContainText("COMPLETED");
    await expect(page.locator(".notice")).toContainText(
      "Citizen confirmation is still required"
    );

    // Step 5: Citizen disputes
    const disputeRes = await request.post(
      `${BACKEND}/api/grievances/${grievanceId}/feedback`,
      {
        data: {
          citizen_token: citizenToken,
          fixed: false,
          note: "Still leaking.",
        },
      }
    );
    expect(disputeRes.ok()).toBeTruthy();
    const dispute = await disputeRes.json();
    expect(dispute.status).toBe("REOPENED");

    // Step 6: Verify status via tracking API
    const trackRes = await request.get(
      `${BACKEND}/api/grievances/${grievanceId}`,
      { headers: { "X-Citizen-Token": citizenToken } }
    );
    expect(trackRes.ok()).toBeTruthy();
    const track = await trackRes.json();
    expect(track.status).toBe("REOPENED");

    // Step 7: Verify work order completion is persisted (AWAITING_CITIZEN not closed)
    expect(track.work_orders?.[0]?.state).toBe("COMPLETED");
    expect(track.work_orders?.[0]?.officer_verified).toBe(1);
  });

  test("sensitive case routes to human review", async ({ page, request }) => {
    const draftRes = await request.post(`${BACKEND}/api/grievances`, {
      data: {
        description: "Streetlight exposed wires near playground.",
        category_id: "C017",
        broad_location: "Bhokar",
      },
    });
    expect(draftRes.ok()).toBeTruthy();
    const draft = await draftRes.json();

    const confirmRes = await request.post(
      `${BACKEND}/api/grievances/${draft.grievance_id}/confirm`,
      { data: { citizen_token: draft.citizen_token } }
    );
    expect(confirmRes.ok()).toBeTruthy();
    const confirm = await confirmRes.json();
    expect(confirm.status).toBe("HUMAN_REVIEW");
  });

  test("incident evidence card creates and adds member", async ({ page, request }) => {
    const draftRes = await request.post(`${BACKEND}/api/grievances`, {
      data: {
        description: "Water supply issue in Bhokar area.",
        category_id: "C003",
        broad_location: "Bhokar",
      },
    });
    expect(draftRes.ok()).toBeTruthy();
    const draft = await draftRes.json();
    const grievanceId = draft.grievance_id;

    await page.goto("/officer");
    await page.fill('input[placeholder="NIVARAN_DEMO_ADMIN_KEY"]', ADMIN_KEY);
    await page.click("button:has-text(\"Load dashboard\")");
    await page.waitForLoadState("networkidle");

    await page.fill('input[placeholder="e.g. INC-001"]', "INC-E2E-001");
    await page.fill(
      'textarea[placeholder="Why do these complaints belong together?"]',
      "Multiple water supply complaints in Bhokar area."
    );
    await page.click('button:has-text("Create incident group")');
    await page.waitForResponse(`${BACKEND}/api/incident-groups`);
    await page.waitForLoadState("networkidle");
    await expect(page.locator(".o-subcard")).toContainText("INC-E2E-001");

    await page.fill(
      'input[placeholder="Grievance ID (e.g. NIV-...)"]',
      grievanceId
    );
    await page.click('button:has-text("Add grievance")');
    await page.waitForResponse(`${BACKEND}/api/incident-members`);
    await page.waitForLoadState("networkidle");
    await expect(page.locator(".o-memory-list")).toContainText(grievanceId);
  });

  test("notification outbox create and refresh", async ({ page, request }) => {
    const draftRes = await request.post(`${BACKEND}/api/grievances`, {
      data: {
        description: "Test grievance for notification.",
        category_id: "C003",
        broad_location: "Bhokar",
      },
    });
    expect(draftRes.ok()).toBeTruthy();
    const draft = await draftRes.json();
    const grievanceId = draft.grievance_id;

    await page.goto("/officer");
    await page.fill('input[placeholder="NIVARAN_DEMO_ADMIN_KEY"]', ADMIN_KEY);
    await page.click("button:has-text(\"Load dashboard\")");
    await page.waitForLoadState("networkidle");

    await page.click('a[href="#audit"]');
    await page.fill('input[placeholder="e.g. NIV-..."]', grievanceId);
    await page.click('button:has-text("Record notification")');
    await page.waitForResponse(`${BACKEND}/api/notifications`);
    await page.waitForLoadState("networkidle");
    await expect(page.locator(".o-memory-list")).toContainText("NOTIF-");
  });

  test("clear_dispute is blocked/disabled", async ({ page }) => {
    await page.goto("/officer");
    await page.fill('input[placeholder="NIVARAN_DEMO_ADMIN_KEY"]', ADMIN_KEY);
    await page.click("button:has-text(\"Load dashboard\")");
    await page.waitForLoadState("networkidle");

    await page.click('a[href="#memory"]');
    await page.waitForLoadState("networkidle");
    await expect(
      page.locator('option[value="clear_dispute"]')
    ).toBeDisabled();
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
    await expect(page.locator("#complaint-description")).toHaveValue(
      "Test complaint text in English."
    );
    await expect(page.locator("#complaint-location")).toHaveValue(
      "TestLocation"
    );
  });

  test("Easy Mode is accessible", async ({ page }) => {
    await page.goto("/citizen");
    await page.waitForLoadState("networkidle");
    await page.click('button:has-text("Easy Mode")');
    await page.waitForLoadState("networkidle");
    await expect(
      page.locator('.easy-mode, [data-easy-mode="true"], [aria-pressed="true"]')
    ).toBeVisible();
  });
});
