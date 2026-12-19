import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/auth/me", (route) => route.fulfill({
    json: { authenticated: true, user_id: "fixture", email: "fixture@example.test", access_status: "active", csrf_token: "fixture-csrf" },
  }));
  await page.route("**/api/session", (route) => route.fulfill({
    json: { language: "vi", plan: null, pending: false, response: null, conversation: [] },
  }));
});

test("confirms allocation and order before sending a 7-day tour", async ({ page }) => {
  const sent: unknown[] = [];
  await page.route("**/api/turns", (route) => {
    sent.push(route.request().postDataJSON().request);
    return route.fulfill({ json: { accepted: true } });
  });
  await page.goto("/");
  await page.locator("#day-count").selectOption("7");
  await page.locator("#destination").fill("Hà Nội, Ninh Bình, Huế, Đà Nẵng");
  await page.getByRole("button", { name: "Xem phân bổ ngày" }).click();
  const form = page.getByRole("group", { name: "Xác nhận tuyến và số ngày" });
  await expect(form).toBeVisible();
  expect(sent).toEqual([]);
  await form.getByRole("combobox", { name: "Số ngày 2", exact: true }).selectOption("1");
  await expect(form.getByText("6/7 ngày", { exact: false })).toBeVisible();
  const submit = page.locator("form.departure-form").getByRole("button", { name: "Tạo lịch trình", exact: true });
  await expect(submit).toBeDisabled();
  await form.getByRole("combobox", { name: "Số ngày 3", exact: true }).selectOption("3");
  await form.getByRole("button", { name: "Xuống 3", exact: true }).click();
  await expect(form.getByRole("textbox", { name: "Điểm đến 3", exact: true })).toHaveValue("Đà Nẵng");
  await form.getByRole("button", { name: "Lên 4", exact: true }).click();
  await expect(form.getByText("7/7 ngày", { exact: true })).toBeVisible();
  await submit.click();
  await expect.poll(() => sent).toEqual([expect.objectContaining({
    destination: "Hà Nội → Ninh Bình → Huế → Đà Nẵng", day_count: 7,
    route_stops: [
      { location: "Hà Nội", days: 2 }, { location: "Ninh Bình", days: 1 },
      { location: "Huế", days: 3 }, { location: "Đà Nẵng", days: 1 },
    ],
  })]);
});

test("preserves a country qualifier and accepts a second destination explicitly", async ({ page }) => {
  await page.goto("/");
  await page.locator("#destination").fill("Paris, France");
  await expect(page.getByRole("button", { name: "Xem phân bổ ngày" })).toHaveCount(0);
  await page.getByRole("button", { name: "Thêm nhiều điểm đến", exact: true }).click();
  const form = page.getByRole("group", { name: "Xác nhận tuyến và số ngày" });
  await expect(form.getByRole("textbox", { name: "Điểm đến 1" })).toHaveValue("Paris, France");
  await form.getByRole("textbox", { name: "Điểm đến 2" }).fill("Lyon, France");
  await expect(form.getByText("2/2 ngày", { exact: true })).toBeVisible();
});

const eightDayRoute = [
  { location: "Hà Nội", days: 1 },
  { location: "Ninh Bình", days: 2 },
  { location: "Đà Nẵng", days: 3 },
  { location: "Nha Trang", days: 2 },
];
const stops = [
  ["Hà Nội", "Hồ Hoàn Kiếm", "Hoan Kiem Lake"],
  ["Ninh Bình", "Khu du lịch Tràng An", "Trang An Landscape Complex"],
  ["Ninh Bình", "Hang Múa", "Mua Cave"],
  ["Đà Nẵng", "Cầu Rồng", "Dragon Bridge"],
  ["Đà Nẵng", "Ngũ Hành Sơn", "Marble Mountains"],
  ["Đà Nẵng", "Bảo tàng Chăm", "Museum of Cham Sculpture"],
  ["Nha Trang", "Hòn Chồng", "Hon Chong"],
  ["Nha Trang", "Tháp Bà Po Nagar", "Po Nagar Cham Towers"],
];
const startDate = "2026-12-19";
const reviewedDestination = eightDayRoute.map(({ location }) => location).join(" → ");
const fixturePlan = {
  plan_id: "fixture-review",
  destination: reviewedDestination,
  revision: 1,
  start_date: startDate,
  day_count: 8,
  route_stops: eightDayRoute,
  entries: stops.map(([city, name, sourceTitle], index) => ({
    id: `fixture-stop-${index + 1}`,
    day_index: index + 1,
    city,
    start_time: "09:00",
    end_time: "10:30",
    place: {
      name, description: "Điểm tham quan kiểm thử.", visit_minutes_estimate: 90,
      travel_minutes_estimate: 20, opening_hours_verified: false,
      source_references: [{ title: sourceTitle, url: `https://citedtrip-fixture.example/${index + 1}` }],
    },
  })),
};
const previousPlan = {
  ...fixturePlan, plan_id: "fixture-previous", destination: "Huế", day_count: 1,
  route_stops: null,
  entries: [{
    ...fixturePlan.entries[0], city: "Huế",
    place: { ...fixturePlan.entries[0].place, name: "Đại Nội Huế" },
  }],
};
const failedDays = [1, 2, 4, 8];
const sourceIssues = failedDays.map((day) => ({
  code: "route_source_mismatch",
  entry_id: `fixture-stop-${day}`,
  message: `Ngày ${day}: nguồn chưa xác nhận ${stops[day - 1][1]} (${stops[day - 1][0]}).`,
}));
const rejection = "Chưa xác minh được nguồn cho các điểm bên dưới. Lịch trình chưa được áp dụng.";

for (const rejected of [false, true]) {
  test(`8-day 1/2/3/2 route ${rejected ? "reports all source issues without replacing the current trip" : "commits the itinerary with eight sourced days"}`, async ({ page }) => {
    await page.clock.setFixedTime(new Date("2026-12-19T12:00:00Z"));
    const duplicateKeys: string[] = [];
    page.on("console", (message) => {
      if (/same key.*route_source_mismatch/.test(message.text())) duplicateKeys.push(message.text());
    });

    let phase: "idle" | "queued" | "done" = "idle";
    const sends: unknown[] = [];
    const csrfHeaders: (string | undefined)[] = [];
    let resets = 0;
    await page.unroute("**/api/session");
    await page.route("**/api/session", (route) => route.fulfill({
      json: {
        language: "vi", conversation: [], visuals_by_entry: {},
        plan: rejected ? previousPlan : phase === "done" ? fixturePlan : null,
        pending: phase === "queued",
        progress: phase === "queued" ? { stage: "queued", percent: 10 } : null,
        response: phase !== "done" ? null : rejected ? {
          status: "rejected", message: rejection, validation_issues: sourceIssues,
        } : {
          status: "committed", message: "Đã áp dụng lịch trình tám ngày.", validation_issues: [],
        },
      },
    }));
    await page.route("**/api/weather?*", (route) => route.fulfill({
      json: { status: "disabled", days: {} },
    }));
    await page.route("**/api/session/reset", (route) => {
      resets++;
      return route.fulfill({ status: 409, json: {} });
    });
    await page.route("**/api/turns", (route) => {
      sends.push(route.request().postDataJSON().request);
      csrfHeaders.push(route.request().headers()["x-csrf-token"]);
      phase = "queued";
      return route.fulfill({ json: { accepted: true } });
    });

    await page.goto("/");
    const form = page.locator("form.departure-form");
    if (rejected) await expect(page.getByRole("heading", { name: "Đại Nội Huế" })).toBeVisible();
    await form.locator("#day-count").selectOption("8");
    await form.locator("#destination").fill(eightDayRoute.map(({ location }) => location).join(", "));
    await form.getByRole("button", { name: "Xem phân bổ ngày" }).click();

    const allocation = form.getByRole("group", { name: "Xác nhận tuyến và số ngày" });
    const submit = form.getByRole("button", { name: rejected ? "Tạo chuyến đi mới" : "Tạo lịch trình", exact: true });
    expect(sends).toEqual([]);
    await allocation.getByRole("combobox", { name: "Số ngày 1", exact: true }).selectOption("1");
    await expect(submit).toBeDisabled();
    await allocation.getByRole("combobox", { name: "Số ngày 3", exact: true }).selectOption("3");
    await expect(allocation.getByText("8/8 ngày", { exact: true })).toBeVisible();
    if (rejected) page.once("dialog", (dialog) => dialog.accept());
    await submit.click();

    await expect(page.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "10");
    expect(sends).toEqual([{ destination: reviewedDestination, start_date: startDate, day_count: 8, route_stops: eightDayRoute }]);
    expect(csrfHeaders).toEqual(["fixture-csrf"]);
    expect(resets).toBe(0);
    phase = "done";

    const result = page.locator(".planner-turn-status").first();
    if (rejected) {
      await expect(result.getByText("Chưa áp dụng thay đổi", { exact: true })).toBeVisible();
      await expect(result.getByText(rejection, { exact: true })).toBeVisible();
      for (const { message } of sourceIssues) await expect(result.getByText(message, { exact: true })).toHaveCount(1);
      await expect(page.getByRole("heading", { name: "Đại Nội Huế" })).toBeVisible();
      await expect(page.locator("#itinerary-day-8")).toHaveCount(0);
      expect(duplicateKeys).toEqual([]);
    } else {
      await expect(result.getByText("Đã cập nhật lịch trình", { exact: true })).toBeVisible();
      for (const [index, [, name, title]] of stops.entries()) {
        const day = page.locator(`#itinerary-day-${index + 1}`);
        await expect(day.getByRole("heading", { name, exact: true })).toBeVisible();
        await expect(day.getByRole("link", { name: title, exact: true })).toHaveAttribute(
          "href", `https://citedtrip-fixture.example/${index + 1}`,
        );
      }
    }
  });
}
