import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ json: { authenticated: false } }),
  );
});

test("rotates the ten backgrounds in order and lets visitors pause", async ({ page }) => {
  await page.clock.install();
  await page.goto("/");
  const picker = page.getByRole("combobox", { name: "Chọn ảnh nền" });
  await expect(picker.locator("option")).toHaveText([
    "Hà Giang", "Hà Nội", "Ninh Bình", "Huế", "Đà Nẵng", "Đà Lạt",
    "Nha Trang", "Thành phố Hồ Chí Minh", "Cần Thơ", "Cà Mau",
  ]);
  await expect(picker).toHaveValue("0");
  await page.clock.fastForward(18_000);
  await expect(picker).toHaveValue("1");
  await expect(page.locator(".landing-scenery-credit strong")).toContainText("Tháp Rùa");

  await page.getByRole("button", { name: "Tạm dừng ảnh nền" }).click();
  await page.clock.fastForward(36_000);
  await expect(picker).toHaveValue("1");
  await picker.selectOption("9");
  await expect(page.locator(".landing-scenery-credit strong")).toHaveText("Cà Mau · Đất Mũi");
  await expect(page.getByRole("link", { name: /^Nguồn ảnh:/ })).toHaveAttribute(
    "href",
    /commons\.wikimedia\.org\/wiki\/File:/,
  );
  await page.getByRole("button", { name: "Tự chuyển ảnh nền" }).click();
  await page.clock.fastForward(18_000);
  await expect(picker).toHaveValue("0");
  await expect(page.getByRole("heading", { name: "Sử dụng ứng dụng qua 5 bước" })).toBeVisible();
});

test("prefers a still background with reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.clock.install();
  await page.goto("/");
  const picker = page.getByRole("combobox", { name: "Chọn ảnh nền" });
  await expect(page.getByRole("button", { name: "Tự chuyển ảnh nền" })).toBeVisible();
  await page.clock.fastForward(36_000);
  await expect(picker).toHaveValue("0");
  await picker.selectOption("4");
  await expect(picker).toHaveValue("4");
  await expect(page.locator(".landing-scenery-picture")).toHaveCount(1);
});
