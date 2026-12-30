import { expect, test } from "@playwright/test";

test("guest starts preview workspace without account and submits with session CSRF", async ({ page }) => {
  let csrf = "guest-csrf-test";
  let turnBody: Record<string, unknown> | undefined;
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: '{"authenticated":false}' }),
  );
  await page.route("**/api/session", async (route) => {
    if (route.request().method() === "POST") {
      return route.fulfill({
        status: 201,
        contentType: "application/json",
        headers: { "set-cookie": "gtp_session=guest-session; Path=/; HttpOnly; SameSite=Lax" },
        body: JSON.stringify({ language: "vi", csrf_token: csrf, plan: null, pending: false, response: null, conversation: [] }),
      });
    }
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ language: "vi", csrf_token: csrf, plan: null, pending: false, response: null, conversation: [] }),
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
  await page.getByRole("button", { name: "Tạo lịch trình" }).click();
  await expect.poll(() => turnBody).toBeDefined();
  expect((turnBody?.request as { day_count: number }).day_count).toBe(2);
});
