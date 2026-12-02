import { randomUUID } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";
import type { AuditEvent, CaseMemoryResult, Insights, OfficerQueue } from "../lib/api";
import { adminKey, backend, casePath, createCase, getQueue, protectedCategory, responseFor } from "./qa-fixtures";

test.use({ timezoneId: "UTC" });
test.beforeEach(() => test.skip(!adminKey, "Set NIVARAN_DEMO_ADMIN_KEY for the officer workflows."));

function keyInput(page: Page) {
  return page.getByPlaceholder("NIVARAN_DEMO_ADMIN_KEY");
}

async function loadDashboard(page: Page) {
  await page.goto("/officer");
  await keyInput(page).fill(adminKey!);
  const paths = ["/api/officer/queue", "/api/officer/insights", "/api/officer/audit"];
  const responses = Promise.all(paths.map(path => responseFor(page, path)));
  await page.getByRole("button", { name: "Load dashboard" }).click();
  const [queue, insights, audit] = await responses;
  for (const response of [queue, insights, audit]) expect(response.status()).toBe(200);
  return {
    queue: await queue.json() as OfficerQueue,
    insights: await insights.json() as Insights,
    audit: await audit.json() as AuditEvent[],
  };
}

test("officer metrics, queue, Radar, SLA and Case Memory match backend records", async ({ page, request }) => {
  const locality = "QA-" + randomUUID();
  const first = await createCase(request, "C003", "Water supply pipeline has a large leak.", locality);
  const second = await createCase(request, "C003", "Leaking pipeline is affecting water supply.", locality);
  const restricted = await createCase(request, await protectedCategory(request), "Synthetic restricted case for filters.", locality);
  expect([first.status, second.status, restricted.status]).toEqual(["ASSIGNED", "ASSIGNED", "HUMAN_REVIEW"]);

  const { queue, insights } = await loadDashboard(page);
  const metric = (label: string) => page.getByRole("article").filter({ has: page.getByText(label, { exact: true }) }).locator(".metric-value");
  await expect(metric("Cases in queue")).toHaveText(String(queue.cases.length));
  await expect(metric("Open work orders")).toHaveText(String(queue.work_orders.filter(order => order.state !== "COMPLETED").length));
  await expect(metric("Incident candidates")).toHaveText(String(insights.incident_candidates.length));
  await expect(metric("SLA alerts")).toHaveText(String(insights.sla_alerts.length));

  const caseQueue = page.locator("#queue");
  const search = caseQueue.getByRole("searchbox");
  const row = (id: string) => caseQueue.getByRole("button").filter({ hasText: id });
  await search.fill(first.grievance_id);
  await expect(row(first.grievance_id)).toBeVisible();
  await expect(row(second.grievance_id)).toHaveCount(0);
  await search.clear();
  await caseQueue.getByRole("combobox", { name: "Status", exact: true }).selectOption("HUMAN_REVIEW");
  await expect(row(restricted.grievance_id)).toBeVisible();
  await expect(row(first.grievance_id)).toHaveCount(0);
  await caseQueue.getByRole("button", { name: "Clear filter" }).click();

  const candidate = insights.incident_candidates.find(group => group.grievance_ids.includes(first.grievance_id));
  if (!candidate) throw new Error("The matching grievances did not produce a Radar candidate");
  expect(candidate.grievance_ids).toEqual([first.grievance_id, second.grievance_id].sort());
  const radar = page.locator("#radar");
  const group = radar.getByRole("listitem").filter({ hasText: first.grievance_id });
  await expect(radar.getByText(insights.analysis_mode, { exact: true })).toBeVisible();
  await expect(group).toContainText(candidate.reason);
  await expect(group).toContainText("REVIEW_REQUIRED");
  await expect(group.getByRole("button", { name: new RegExp(second.grievance_id) })).toBeVisible();
  await group.getByRole("button", { name: new RegExp(first.grievance_id) }).click();
  await expect(row(first.grievance_id)).toHaveAttribute("aria-pressed", "true");
  const detail = page.locator("#case-detail");
  await expect(detail).toContainText(first.grievance_id);
  await expect(detail).toContainText("Water supply pipeline has a large leak.");

  const memoryResponse = responseFor(page, "/api/officer/case-memory/" + first.grievance_id);
  await detail.getByRole("button", { name: "Find supporting past cases" }).click();
  const response = await memoryResponse;
  expect(response.status()).toBe(200);
  const memory = await response.json() as CaseMemoryResult;
  expect(memory.retrieval_mode).toBe("LEXICAL_BASELINE_NOT_VECTOR_RAG");
  expect(memory.supporting_cases.length).toBeGreaterThan(0);
  const memoryPanel = page.locator("#memory");
  await expect(memoryPanel.getByText(memory.retrieval_mode, { exact: true })).toBeVisible();
  await expect(memoryPanel.getByText(/Scores combine shared terms, category and broad locality/)).toBeVisible();
  for (const match of memory.supporting_cases) {
    const matchRow = memoryPanel.getByRole("listitem").filter({ hasText: match.historical_grievance_id });
    await expect(matchRow).toContainText(match.basis);
    await expect(matchRow).toContainText("score " + match.score);
  }

  const sla = page.locator("#sla");
  const clock = sla.getByRole("combobox", { name: "Simulated clock" });
  await expect(sla.getByText(/Test clock/)).toHaveCount(0);
  const simulatedResponse = responseFor(page, "/api/officer/insights?simulate_days_ahead=4");
  await clock.selectOption("4");
  const simulated = await simulatedResponse;
  expect(simulated.status()).toBe(200);
  const simulatedData = await simulated.json() as Insights;
  expect(simulatedData.simulated_clock).toBe(true);
  expect(simulatedData.simulated_days_ahead).toBe(4);
  const alert = simulatedData.sla_alerts.find(item => item.grievance_id === first.grievance_id);
  if (!alert) throw new Error("The simulated clock did not produce an SLA alert for the fixture");
  expect(alert.severity).toBe("OVERDUE");
  expect(alert.due_at).toBe(queue.cases.find(item => item.grievance_id === first.grievance_id)?.due_at);
  await expect(sla.getByText("Test clock +4", { exact: true })).toBeVisible();
  const alertRow = sla.getByRole("listitem").filter({ hasText: first.grievance_id });
  await expect(alertRow).toContainText(alert.severity);
  await expect(alertRow).toContainText(new Date(alert.due_at).toLocaleString("en", { timeZone: "UTC" }));
  await expect(alertRow).toContainText(alert.basis);
  await expect(metric("SLA alerts (simulated)")).toHaveText(String(simulatedData.sla_alerts.length));

  await page.route(backend + "/api/officer/insights?simulate_days_ahead=5", route => route.abort(), { times: 1 });
  await clock.selectOption("5");
  await expect(sla.getByText("Insights could not be loaded.")).toBeVisible();
  const realClock = responseFor(page, "/api/officer/insights");
  await clock.selectOption("0");
  expect((await realClock).status()).toBe(200);
  await expect(sla.getByText(/Test clock/)).toHaveCount(0);
  await expect(metric("SLA alerts")).toHaveText(String(insights.sla_alerts.length));
});

test("officer workbench restricts protected records and both audit views reflect the selected case", async ({ page, request }) => {
  const description = "Synthetic confidential complaint marker for QA.";
  const privateLocality = "Private QA locality";
  const restricted = await createCase(request, await protectedCategory(request), description, privateLocality);
  const routine = await createCase(request, "C003", "Water supply pipeline leak for audit filtering.");
  const { queue, audit } = await loadDashboard(page);
  expect(queue.work_orders.some(order => order.grievance_id === restricted.grievance_id)).toBe(false);
  const caseQueue = page.locator("#queue");
  await caseQueue.getByRole("searchbox").fill(privateLocality);
  await expect(caseQueue.getByRole("button").filter({ hasText: restricted.grievance_id })).toHaveCount(0);
  await caseQueue.getByRole("searchbox").fill(restricted.grievance_id);
  await caseQueue.getByRole("button").filter({ hasText: restricted.grievance_id }).click();

  const detail = page.locator("#case-detail");
  const review = page.locator("#human-review");
  await expect(review).toHaveCount(1);
  await expect(page.locator("#notifications")).toHaveCount(1);
  await expect(detail).toContainText("Description withheld");
  await expect(review.getByRole("paragraph").filter({ hasText: /^Protected details withheld\.$/ })).toBeVisible();
  await expect(review.getByRole("button", { name: /Complete work order.*unavailable/ })).toBeDisabled();
  await expect(review).toContainText("Supporting evidence is unavailable for sensitive or identity-protected cases");
  await expect(page.getByText(description, { exact: false })).toHaveCount(0);
  await expect(page.getByText(privateLocality, { exact: false })).toHaveCount(0);

  const memory = page.locator("#memory");
  await memory.getByRole("button", { name: "Find supporting past cases" }).click();
  await expect(memory.getByText("Lookup not permitted.")).toBeVisible();

  const expected = audit.filter(event => event.grievance_id === restricted.grievance_id)
    .sort((a, b) => a.created_at.localeCompare(b.created_at));
  expect(expected.map(event => event.action)).toEqual(["DRAFT_CREATED", "POLICY_GATE", "ASSIGN_OR_ESCALATE"]);
  const trust = page.locator("#trust-trail");
  await expect(trust.getByRole("listitem").filter({ hasText: "Human review requested" })).toContainText("1 event");
  await expect(trust.getByRole("listitem").filter({ hasText: "Work completion recorded" })).toContainText("Not recorded in audit");
  const entries = trust.getByRole("list", { name: "Chronological audit events" }).getByRole("listitem");
  await expect(entries).toHaveCount(expected.length);
  for (const [index, event] of expected.entries()) {
    const entry = entries.nth(index);
    await expect(entry).toContainText(event.actor);
    await expect(entry).toContainText(event.action);
    await expect(entry.locator("time")).toHaveAttribute("datetime", event.created_at);
  }
  await expect(trust.locator(".audit-reason")).toHaveCount(0);

  await detail.getByRole("button", { name: "Show this case's audit" }).click();
  const auditPanel = page.locator("#audit");
  const filter = auditPanel.getByRole("searchbox");
  await expect(auditPanel.getByRole("listitem")).toHaveCount(expected.length);
  await filter.fill("SYSTEM_ROUTER");
  await expect(auditPanel.getByRole("listitem")).toHaveCount(1);
  await expect(auditPanel.getByRole("listitem")).toContainText("ASSIGN_OR_ESCALATE");
  await auditPanel.getByRole("button", { name: "Show all cases" }).click();
  await filter.fill(routine.grievance_id);
  await expect(auditPanel.getByRole("listitem")).toHaveCount(audit.filter(event => event.grievance_id === routine.grievance_id).length);
  await expect(auditPanel.getByRole("listitem").filter({ hasText: restricted.grievance_id })).toHaveCount(0);
  await keyInput(page).clear();
  await expect(review).toHaveCount(1);
  await expect(page.locator("#notifications")).toHaveCount(1);
  await expect(page.getByText(restricted.grievance_id, { exact: true })).toHaveCount(0);
});

test("officer revalidates a stale work order and discards an in-flight queue after changing keys", async ({ page, request }) => {
  const draft = await createCase(request, "C003", "Synthetic water pipeline leak for stale queue QA.");
  const { queue } = await loadDashboard(page);
  const order = queue.work_orders.find(item => item.grievance_id === draft.grievance_id);
  if (!order) throw new Error("Missing work order for stale-queue fixture");
  const orders = page.locator("#work-orders");
  const complete = orders.getByRole("button", { name: "Record officer completion claim" });
  await orders.getByRole("button").filter({ hasText: draft.grievance_id }).click();
  const note = orders.getByLabel("Completion note", { exact: false });
  await note.fill("Short note");
  await expect(complete).toBeDisabled();
  await note.fill("The officer recorded a repair and checked the water pressure.");
  await expect(complete).toBeEnabled();

  const disputed = await request.post(backend + casePath(draft) + "/feedback", {
    data: { citizen_token: draft.citizen_token, fixed: false },
  });
  expect(disputed.status()).toBe(200);
  expect((await disputed.json()).status).toBe("REOPENED");
  let completionAttempts = 0;
  page.on("request", req => {
    if (req.method() === "POST" && req.url().endsWith(`/work-orders/${order.work_order_id}/complete`)) completionAttempts++;
  });
  await complete.click();
  await expect(orders.getByRole("status")).toContainText("This work order is no longer eligible");
  await expect(complete).toBeDisabled();
  expect(completionAttempts).toBe(0);
  expect((await getQueue(request)).work_orders.find(item => item.work_order_id === order.work_order_id)?.state).toBe("CREATED");

  let releaseQueue!: () => void;
  let signalHeld!: () => void;
  const held = new Promise<void>(resolve => { signalHeld = resolve; });
  const release = new Promise<void>(resolve => { releaseQueue = resolve; });
  const queueUrl = backend + "/api/officer/queue";
  await page.route(queueUrl, async route => {
    const response = await route.fetch();
    signalHeld();
    await release;
    await route.fulfill({ response });
  }, { times: 1 });
  const dashboard = page.getByRole("button", { name: "Load dashboard" });
  await dashboard.click();
  await held;
  const oldQueue = responseFor(page, "/api/officer/queue");
  try {
    await keyInput(page).fill("invalid-qa-key");
    await expect(page.locator("#queue").getByText(draft.grievance_id, { exact: true })).toHaveCount(0);
  } finally {
    releaseQueue();
  }
  expect((await oldQueue).status()).toBe(200);
  const denied = responseFor(page, "/api/officer/queue");
  await dashboard.click();
  expect((await denied).status()).toBe(403);
  await expect(page.locator("#queue").getByText("Queue access denied (403).")).toBeVisible();
  await expect(page.getByText(draft.grievance_id, { exact: true })).toHaveCount(0);
  await expect(page.locator(".metric-value.is-unavailable")).toHaveCount(4);
});
