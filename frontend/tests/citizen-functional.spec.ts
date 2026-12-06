import { expect, test } from "@playwright/test";
import { SESSION_KEY } from "../lib/auth";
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
  const draftBodies: Record<string, unknown>[] = [];
  page.on("request", req => {
    if (req.method() === "POST" && req.url().startsWith(backend + "/api/grievances")) {
      const path = new URL(req.url()).pathname;
      draftPosts.push(path);
      if (path === "/api/grievances") draftBodies.push(req.postDataJSON() as Record<string, unknown>);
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
  expect(draftBodies.length).toBe(2);
  for (const body of draftBodies) {
    expect(body).not.toHaveProperty("district_code");
    expect(body).not.toHaveProperty("subdistrict_code");
  }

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

test("citizen navigation keeps its labels and avoids document overflow at supported widths", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 900 });
  await page.goto("/citizen/dashboard");
  const navigation = page.getByRole("complementary", { name: "Citizen navigation" });
  await expect(navigation).toBeVisible();
  await expect(navigation.locator("nav a span")).toHaveCount(7);
  const routes = ["/", "/citizen", "/citizen/dashboard", "/citizen/grievances", "/citizen/drafts", "/citizen/notifications", "/citizen/profile", "/track", "/setu"];
  for (const width of [320, 390, 768, 1672]) {
    await page.setViewportSize({ width, height: 900 });
    for (const route of routes) {
      const response = await page.goto(route, { waitUntil: "domcontentloaded" });
      expect(response?.status(), `${route} should load at ${width}px`).toBe(200);
      const hasHorizontalOverflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
      expect(hasHorizontalOverflow, `${route} should fit within ${width}px`).toBe(false);
    }
  }
});

test("signed-in citizens can track grievances owned by their account", async ({ page }) => {
  const grievanceId = "NIV-123456789A";
  const accountToken = "synthetic-account-session";
  const requests: Array<Record<string, string>> = [];
  await page.addInitScript(({ key, value }) => sessionStorage.setItem(key, value), { key: SESSION_KEY, value: accountToken });
  await page.route(`${backend}/api/grievances/${grievanceId}`, async route => {
    requests.push(route.request().headers());
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        grievance_id: grievanceId,
        description_redacted: "Synthetic account-owned tracking test.",
        category_id: "C003",
        status: "ASSIGNED",
        broad_location: "Synthetic locality",
        audit: [],
      }),
    });
  });
  await page.route(`${backend}/api/grievances/${grievanceId}/evidence`, route =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ evidence: [] }) }));

  await page.goto("/track");
  await page.getByLabel("Grievance reference").fill(grievanceId);
  await expect(page.getByLabel("Private tracking token")).toBeVisible();
  await page.getByRole("button", { name: "Track my complaint" }).click();
  await expect(page.getByRole("heading", { name: grievanceId })).toBeVisible();
  expect(requests[0].authorization).toBe(`Bearer ${accountToken}`);
  expect(requests[0]["x-citizen-token"]).toBeUndefined();
});

test("signed-in citizens need a legacy token, and account auth cannot bypass ownership", async ({ page }) => {
  const accountToken = "synthetic-account-session";
  const otherCitizenId = "NIV-123456789B";
  const legacyId = "NIV-123456789C";
  const otherCitizenToken = "synthetic-other-citizen-tracking-token";
  const legacyToken = "synthetic-legacy-tracking-token";
  const lookupHeaders: Array<Record<string, string>> = [];
  const feedbackHeaders: Array<Record<string, string>> = [];
  const accountRequestBody: Record<string, unknown>[] = [];
  await page.addInitScript(({ key, value }) => sessionStorage.setItem(key, value), { key: SESSION_KEY, value: accountToken });
  await page.route(`${backend}/api/grievances/${otherCitizenId}`, async route => {
    lookupHeaders.push(route.request().headers());
    await route.fulfill({ status: 403, contentType: "application/json", body: JSON.stringify({ detail: "Case belongs to another citizen account" }) });
  });
  await page.route(`${backend}/api/grievances/${legacyId}`, async route => {
    const headers = route.request().headers();
    lookupHeaders.push(headers);
    if (headers.authorization !== `Bearer ${accountToken}` || headers["x-citizen-token"] !== legacyToken) {
      await route.fulfill({ status: 403, contentType: "application/json", body: JSON.stringify({ detail: "Tracking credentials required" }) });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        grievance_id: legacyId,
        description_redacted: "Synthetic legacy tracking test.",
        category_id: "C003",
        status: "AWAITING_CITIZEN",
        broad_location: "Synthetic locality",
        audit: [],
      }),
    });
  });
  await page.route(`${backend}/api/grievances/${legacyId}/evidence`, route =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ evidence: [] }) }));
  await page.route(`${backend}/api/grievances/${legacyId}/feedback`, async route => {
    feedbackHeaders.push(route.request().headers());
    accountRequestBody.push(route.request().postDataJSON() as Record<string, unknown>);
    await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ status: "CLOSED" }) });
  });

  await page.goto("/track");
  const reference = page.getByLabel("Grievance reference");
  const token = page.getByLabel("Private tracking token");
  const lookup = page.getByRole("button", { name: "Track my complaint" });
  await reference.fill(otherCitizenId);
  await lookup.click();
  await expect(page.getByRole("heading", { name: otherCitizenId })).toHaveCount(0);
  expect(lookupHeaders[0].authorization).toBe(`Bearer ${accountToken}`);
  expect(lookupHeaders[0]["x-citizen-token"]).toBeUndefined();
  await token.fill(otherCitizenToken);
  await lookup.click();
  await expect(page.getByRole("heading", { name: otherCitizenId })).toHaveCount(0);
  expect(lookupHeaders[1].authorization).toBe(`Bearer ${accountToken}`);
  expect(lookupHeaders[1]["x-citizen-token"]).toBe(otherCitizenToken);

  await reference.fill(legacyId);
  await expect(token).toHaveValue("");
  await lookup.click();
  await expect(page.getByRole("heading", { name: legacyId })).toHaveCount(0);
  await token.fill(legacyToken);
  await lookup.click();
  await expect(page.getByRole("heading", { name: legacyId })).toBeVisible();
  expect(lookupHeaders[3].authorization).toBe(`Bearer ${accountToken}`);
  expect(lookupHeaders[3]["x-citizen-token"]).toBe(legacyToken);

  await page.getByRole("button", { name: "Yes, my problem is fixed" }).click();
  const feedbackRequest = page.waitForRequest(request =>
    request.url() === `${backend}/api/grievances/${legacyId}/feedback` && request.method() === "POST");
  await page.getByRole("button", { name: "Confirm my response" }).click();
  await feedbackRequest;
  expect(accountRequestBody[0]).toMatchObject({ citizen_token: legacyToken, resolution: "resolved" });
  expect(feedbackHeaders[0].authorization).toBe(`Bearer ${accountToken}`);
  expect(feedbackHeaders[0]["x-citizen-token"]).toBeUndefined();
});

test("voice recording reports an unavailable transcription model without calling it empty speech", async ({ page }) => {
  test.setTimeout(30_000);
  await page.addInitScript(() => {
    class MockMediaRecorder {
      state = "inactive";
      mimeType = "audio/webm";
      ondataavailable: ((event: { data: Blob }) => void) | null = null;
      onstop: (() => void) | null = null;
      start() { this.state = "recording"; }
      stop() {
        this.state = "inactive";
        this.ondataavailable?.({ data: new Blob(["synthetic audio"], { type: this.mimeType }) });
        this.onstop?.();
      }
    }
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: { getUserMedia: async () => ({ getTracks: () => [{ stop() {} }] }) },
    });
    Object.defineProperty(window, "MediaRecorder", { configurable: true, value: MockMediaRecorder });
  });
  await page.route("**/api/voice/transcribe", route => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ status: "MODEL_UNAVAILABLE", transcript: "", editable_transcript: "", real_call: false }),
  }));
  await page.goto("/citizen");
  await page.locator("#voice-reporting summary").click();
  await page.getByRole("button", { name: "Record", exact: true }).click();
  await page.getByRole("button", { name: "Stop", exact: true }).click();
  await page.getByRole("checkbox", { name: /I consent to upload this recording/ }).check();
  await page.getByRole("button", { name: "Transcribe recording", exact: true }).click();
  await expect(page.locator("#voice-reporting").getByRole("alert")).toContainText("The transcription service is currently unavailable");
});

for (const resolution of ["resolved", "unresolved", "partial"] as const) {
  const scenario = resolution === "resolved" ? "confirmed closure" : resolution === "partial" ? "partial resolution with evidence metadata" : "a reopening dispute";
  test(`citizen tracking records ${scenario} after review`, async ({ page, request }) => {
    test.skip(!adminKey, "Set NIVARAN_DEMO_ADMIN_KEY for a real work-order fixture.");
    const draft = await createCase(request, "C003", "The water supply pipe has been leaking since yesterday.");
    expect(draft.status).toBe("ASSIGNED");
    const path = casePath(draft);
    const lookup = page.getByRole("button", { name: "Track my complaint" });
    const token = page.getByLabel("Private tracking token");
    await page.goto("/track");
    await page.getByLabel("Grievance reference").fill(draft.grievance_id);
    if (resolution === "resolved") {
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
    const verdict = resolution === "resolved"
      ? confirm
      : resolution === "partial"
        ? page.getByRole("button", { name: "Partly fixed — more work is needed" })
        : page.getByRole("button", { name: "No, my problem is still unresolved" });
    await verdict.click();
    await expect(current).toContainText("Awaiting your verdict");
    await page.getByRole("button", { name: "Cancel", exact: true }).click();
    await expect(page.getByRole("button", { name: "Confirm my response" })).toHaveCount(0);
    await verdict.click();
    if (resolution === "partial") {
      await page.getByLabel("Evidence type").selectOption("photo");
      await page.getByLabel("Short description").fill("A photo of the still-leaking pipe joint is available.");
      await page.getByLabel("Optional note to the officer").fill("The leak continues after part of the pipe was replaced.");
    }
    const evidenceRecorded = resolution === "partial" ? responseFor(page, path + "/evidence", "POST") : null;
    const recorded = responseFor(page, path + "/feedback", "POST");
    await page.getByRole("button", { name: "Confirm my response" }).click();
    const feedbackResponse = await recorded;
    expect(feedbackResponse.status()).toBe(200);
    if (evidenceRecorded) {
      const evidenceResponse = await evidenceRecorded;
      expect(evidenceResponse.status()).toBe(201);
      expect(evidenceResponse.request().postDataJSON()).toMatchObject({
        evidence_type: "photo",
        caption: "A photo of the still-leaking pipe joint is available.",
        idempotency_key: expect.stringMatching(/^[0-9a-f-]{36}$/i),
      });
    }
    await expect(current).toContainText(resolution === "resolved" ? "Closed" : resolution === "partial" ? "Partially resolved" : "Reopened");
    if (resolution === "partial") {
      await expect(page.getByText("A photo of the still-leaking pipe joint is available.", { exact: false })).toBeVisible();
      expect(await feedbackResponse.request().postDataJSON()).toMatchObject({
        resolution: "partial",
        note: "The leak continues after part of the pipe was replaced.",
        evidence_ids: [expect.stringMatching(/^EVD-/)],
      });
    }

    const persisted = await request.get(backend + path, { headers: { "X-Citizen-Token": draft.citizen_token } });
    expect(persisted.status()).toBe(200);
    const record = await persisted.json();
    const expectedStatus = resolution === "resolved" ? "CLOSED" : resolution === "partial" ? "PARTIALLY_RESOLVED" : "REOPENED";
    const expectedActions = ["DRAFT_CREATED", "POLICY_GATE", "ASSIGN_OR_ESCALATE", "WORK_COMPLETED"];
    const expectedTimeline = ["Draft created", "Category policy evaluated", "Routing decision recorded", "Officer reported completion"];
    if (resolution === "partial") {
      expectedActions.push("CITIZEN_EVIDENCE_ADDED", "PARTIAL_RESOLUTION");
      expectedTimeline.push("Citizen evidence description recorded", "Citizen reported partial resolution");
    } else {
      expectedActions.push(resolution === "resolved" ? "AUTO_CLOSE" : "DISPUTE");
      expectedTimeline.push(resolution === "resolved" ? "Closure permitted" : "Citizen disputed resolution");
    }
    expect(record.status).toBe(expectedStatus);
    expect(record.audit.map((event: { action: string }) => event.action)).toEqual(expectedActions);
    await expect(timeline.locator("li").filter({ has: page.locator("time") }).locator("strong")).toHaveText(expectedTimeline);
    expect(await timeline.locator("time").evaluateAll(elements => elements.map(el => el.getAttribute("datetime"))))
      .toEqual(record.audit.map((event: { created_at: string }) => event.created_at));
  });
}
