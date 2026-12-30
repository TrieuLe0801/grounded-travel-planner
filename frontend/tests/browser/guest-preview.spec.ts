import { expect, test } from "@playwright/test";

test("guest starts preview workspace without account and submits with session CSRF", async ({ page }) => {
  let sessions = 0;
  let csrf = "guest-csrf-test";
  let turnBody: Record<string, unknown> | undefined;
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: '{"authenticated":false}' }),
  );
  await page.route("**/api/session", async (route) => {
    if (route.request().method() === "POST") {
      sessions++;
      return route.fulfill({
        status: 201,
        contentType: "application/json",
        headers: { "set-cookie": "gtp_session=guest-session; Path=/; HttpOnly; SameSite=Lax" },
        body: JSON.stringify({ language: "vi", csrf_token: csrf, thread_id: "public-thread-id", plan: null, pending: false, response: null, conversation: [] }),
      });
    }
    if (!sessions) return route.fulfill({ status: 401, json: {} });
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ language: "vi", csrf_token: csrf, thread_id: "public-thread-id", plan: null, pending: false, response: null, conversation: [] }),
    });
  });
  await page.route("**/api/turns", async (route) => {
    expect(route.request().headers()["x-csrf-token"]).toBe(csrf);
    turnBody = route.request().postDataJSON() as Record<string, unknown>;
    return route.fulfill({ status: 202, contentType: "application/json", body: '{"accepted":true}' });
  });

  await page.goto("/");
  await page.getByRole("button", { name: "Dùng thử không cần tài khoản" }).click();
  await expect(page.getByLabel("Điểm đến")).toBeVisible();
  await expect(page.locator("#day-count option")).toHaveCount(3);
  await expect(page.locator("form #guest-trip-day-limit")).toContainText("tối đa 3 ngày");
  await expect(page.locator("#day-count")).toHaveAccessibleDescription("Lịch trình xem trước tối đa 3 ngày");
  if (page.viewportSize()!.width < 640) {
    const intro = (await page.locator(".trip-introduction").boundingBox())!;
    const form = (await page.locator("form.departure-form").boundingBox())!;
    expect(form.y).toBeLessThan(intro.y);
  }
  await page.getByLabel("Điểm đến").fill("Huế");
  await page.reload();
  await expect(page.getByLabel("Điểm đến")).toHaveValue("Huế");
  expect(sessions).toBe(1);
  await page.getByRole("button", { name: "Tạo lịch trình" }).click();
  await expect.poll(() => turnBody).toBeDefined();
  expect((turnBody?.request as { day_count: number }).day_count).toBe(2);
});

test("an expired preview does not start another session on reload", async ({ page }) => {
  let expired = false;
  let sessions = 0;
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: { authenticated: false } }));
  await page.route("**/api/session", (route) => {
    if (route.request().method() === "POST") sessions++;
    if (expired) return route.fulfill({ status: 401, json: {} });
    return route.fulfill({ json: {
      language: "vi", csrf_token: "guest-fixture", thread_id: "existing-thread",
      plan: null, pending: false, response: null, conversation: [],
    } });
  });
  await page.goto("/");
  await expect(page.getByLabel("Điểm đến")).toBeVisible();
  await page.getByLabel("Điểm đến").fill("Huế");
  expired = true;
  await page.reload();
  await expect(page.getByRole("button", { name: "Dùng thử không cần tài khoản" })).toBeVisible();
  await expect(page.getByLabel("Điểm đến")).toHaveCount(0);
  expect(sessions).toBe(0);
});
