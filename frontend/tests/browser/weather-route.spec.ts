import { expect, test } from "@playwright/test";

test("route forecasts stay in their own day and identify every stop city", async ({ page }) => {
  await page.route("**/api/auth/me", (route) => route.fulfill({
    json: { authenticated: true, user_id: "fixture", email: "fixture@example.test", access_status: "active" },
  }));
  await page.route("**/api/session", (route) => route.fulfill({
    json: {
      language: "vi", pending: false, response: null, conversation: [], visuals_by_entry: {},
      plan: {
        plan_id: "fixture-route", revision: 1, destination: "Đà Nẵng → Hội An",
        day_count: 3, start_date: "2026-12-14", entries: [], summary: "",
      },
    },
  }));
  await page.route("**/api/weather?*", (route) => route.fulfill({
    json: {
      status: "ok",
      days: { "2026-12-16": { status: "unresolved" } },
      places_by_date: {
        "2026-12-14": [
          { location: "Đà Nẵng, Việt Nam", forecast: { status: "forecast", code: 0, low_c: 19, high_c: 28, rain_max: 0 } },
        ],
        "2026-12-15": [
          { location: "Đà Nẵng, Việt Nam", forecast: { status: "forecast", code: 3, low_c: 20, high_c: 26, rain_max: 10 } },
          { location: "Hội An, Việt Nam", forecast: { status: "forecast", code: 53, low_c: 22, high_c: 25, rain_max: 80 } },
          { location: "Đà Lạt", forecast: { status: "route_limit" } },
        ],
      },
    },
  }));
  await page.goto("/");
  const first = page.locator("#itinerary-day-1");
  const second = page.locator("#itinerary-day-2");
  const third = page.locator("#itinerary-day-3");
  await expect(first.getByText("Đà Nẵng, Việt Nam", { exact: false })).toBeVisible();
  await expect(first.getByText("Hội An, Việt Nam", { exact: false })).toHaveCount(0);
  await expect(first.getByText("Khả năng mưa cao nhất: 0%")).toBeVisible();
  await expect(second.getByText("Đà Nẵng, Việt Nam", { exact: false })).toBeVisible();
  await expect(second.getByText("Hội An, Việt Nam", { exact: false })).toBeVisible();
  await expect(second.getByText("Khả năng mưa cao nhất: 80%")).toBeVisible();
  await expect(second.getByText("Đà Lạt", { exact: false })).toBeVisible();
  await expect(second.getByText("Chưa tra cứu: dự báo chỉ áp dụng cho 6 thành phố đầu tiên trong lịch trình.")).toBeVisible();
  await expect(first.getByText("Chưa tra cứu", { exact: false })).toHaveCount(0);
  await expect(third.getByText("Chưa xác định được địa điểm để dự báo thời tiết.")).toBeVisible();
});
