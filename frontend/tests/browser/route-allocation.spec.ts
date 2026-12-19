import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/auth/me", (route) => route.fulfill({
    json: { authenticated: true, user_id: "fixture", email: "fixture@example.test", access_status: "active" },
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
