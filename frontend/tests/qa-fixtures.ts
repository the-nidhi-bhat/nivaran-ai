import { expect, type APIRequestContext, type Page } from "@playwright/test";
import type { Category, DraftResponse, OfficerQueue } from "../lib/api";

export const backend = process.env.BACKEND_URL!;
export const adminToken = process.env.NIVARAN_OFFICER_BEARER_TOKEN || "";
export const adminKey = adminToken;
export const adminHeaders = () => ({ Authorization: `Bearer ${adminToken}` });

export function responseFor(page: Page, path: string, method = "GET") {
  return page.waitForResponse(response =>
    response.url() === backend + path && response.request().method() === method);
}

export async function protectedCategory(request: APIRequestContext) {
  const response = await request.get(backend + "/api/categories");
  expect(response.status()).toBe(200);
  const category = (await response.json() as Category[]).find(row => row.sensitive && row.identity_hiding);
  if (!category) throw new Error("The Category Master has no sensitive, identity-protected QA category");
  return category.category_id;
}

export async function createCase(
  request: APIRequestContext, categoryId: string, description: string, locality = "Bhokar",
) {
  const response = await request.post(backend + "/api/grievances", {
    data: { description, category_id: categoryId, broad_location: locality },
  });
  expect(response.status()).toBe(201);
  const draft = await response.json() as DraftResponse;
  const confirm = await request.post(backend + casePath(draft) + "/confirm", {
    data: { citizen_token: draft.citizen_token },
  });
  expect(confirm.status()).toBe(200);
  return { ...draft, status: (await confirm.json()).status as string };
}

export const casePath = (draft: DraftResponse) => "/api/grievances/" + draft.grievance_id;

export async function getQueue(request: APIRequestContext): Promise<OfficerQueue> {
  const response = await request.get(backend + "/api/officer/queue", { headers: adminHeaders() });
  expect(response.status()).toBe(200);
  return response.json();
}
