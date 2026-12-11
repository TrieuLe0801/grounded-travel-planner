import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ json: { authenticated: false } }),
  );
});

test("rotates pictures without controls, and keeps the backdrop viewport-sized", async ({
  page,
}, testInfo) => {
  await page.clock.install();
  await page.goto("/");
  const credit = page.locator(".landing-scenery-credit strong");
  const currentImage = page.locator(".landing-scenery-picture.is-current img");
  await expect(credit).toContainText("Hà Giang");
  await expect.poll(() => currentImage.evaluate((image: HTMLImageElement) =>
    image.complete && image.naturalWidth >= 1000 && image.naturalHeight >= 1300,
  )).toBe(true);
  if (testInfo.project.name === "mobile-chromium") {
    await expect.poll(() => currentImage.evaluate((image: HTMLImageElement) => image.currentSrc))
      .toContain("hagiang-mobile");
  }
  await expect(page.getByRole("button", { name: "Tạm dừng ảnh nền" })).toHaveCount(0);
  await expect(page.getByRole("combobox", { name: "Chọn ảnh nền" })).toHaveCount(0);

  const viewportGeometry = () => page.locator(".landing-scenery").evaluate((element) => {
    const rect = element.getBoundingClientRect();
    return [Math.round(rect.top), Math.round(rect.height)];
  });
  const before = await viewportGeometry();
  await page.getByRole("heading", { name: "Lưu khi sẵn sàng" }).scrollIntoViewIfNeeded();
  expect(await viewportGeometry()).toEqual(before);
  expect(before[0]).toBe(0);
  expect(before[1]).toBeLessThan(await page.locator(".explore-landing").evaluate((element) => element.scrollHeight));

  await page.clock.fastForward(18_000);
  await expect(credit).toContainText("Hà Nội · Tháp Rùa");
  await expect(page.getByRole("link", { name: /^Nguồn ảnh:/ })).toHaveAttribute(
    "href",
    /commons\.wikimedia\.org\/wiki\/File:/,
  );
});

test("keeps a still background with reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.clock.install();
  await page.goto("/");
  const credit = page.locator(".landing-scenery-credit strong");
  await expect(credit).toContainText("Hà Giang");
  await page.clock.fastForward(36_000);
  await expect(credit).toContainText("Hà Giang");
  await expect(page.locator(".landing-scenery-picture")).toHaveCount(1);
});
