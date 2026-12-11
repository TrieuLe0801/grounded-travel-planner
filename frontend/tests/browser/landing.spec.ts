import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: '{"authenticated":false}' }),
  );
});

test("public guide follows the selected language", async ({ page }, testInfo) => {
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("lang", "vi-VN");
  await expect(page.locator("#how-to-use h3")).toHaveCount(5);
  await page.getByRole("button", { name: "Chuyển sang tiếng Anh" }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "en-US");
  await expect(page.getByRole("heading", { name: "Use the planner in 5 steps" })).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("landing-en.png"), fullPage: true });
});

test("remember login is opt-in for every direct account action", async ({ page }, testInfo) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.route("**/api/auth/login?**", (route) => route.fulfill({ status: 204 }));
  const actions = [
    ["Tiếp tục với Google", "google"],
    ["Đăng nhập bằng email và mật khẩu", "email"],
    ["Đăng ký bằng email", "signup"],
    ["Đăng nhập bằng mã email", "otp"],
  ] as const;
  for (const [label, intent] of actions) {
    await page.goto("/");
    const remember = page.getByRole("checkbox", { name: "Giữ đăng nhập trên thiết bị này" });
    await expect(remember).not.toBeChecked();
    const ordinary = page.waitForRequest((request) => request.url().includes("/api/auth/login?"));
    await page.getByRole("button", { name: label }).click();
    const ordinaryUrl = new URL((await ordinary).url());
    expect(ordinaryUrl.searchParams.get("intent")).toBe(intent);
    expect(ordinaryUrl.searchParams.has("remember_login")).toBe(false);

    await page.goto("/");
    await remember.check();
    const persistent = page.waitForRequest((request) => request.url().includes("/api/auth/login?"));
    await page.getByRole("button", { name: label }).click();
    const persistentUrl = new URL((await persistent).url());
    expect(persistentUrl.searchParams.get("intent")).toBe(intent);
    expect(persistentUrl.searchParams.get("remember_login")).toBe("true");
  }
  await page.goto("/");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Chuyển sang tiếng Anh" }).click();
  await expect(page.getByRole("checkbox", { name: "Keep me signed in on this device" })).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("remember-login-en-390.png"), fullPage: true });
});

test("authenticated open tab rechecks login before persistent cookie ages out", async ({ page }) => {
  await page.clock.install();
  let authChecks = 0;
  await page.route("**/api/auth/me", (route) => {
    authChecks += 1;
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        authenticated: true,
        user_id: "test-user",
        email: "traveler@example.test",
        csrf_token: "test-csrf",
        access_status: "active",
        is_admin: false,
        login_methods: ["google"],
      }),
    });
  });
  await page.route("**/api/session", (route) => route.fulfill({
    status: 200,
    contentType: "application/json",
    body: JSON.stringify({ language: "vi", plan: null, pending: false, response: null, conversation: [] }),
  }));
  await page.goto("/");
  await expect(page.getByLabel("Điểm đến")).toBeVisible();
  const initialChecks = authChecks;
  expect(initialChecks).toBeGreaterThanOrEqual(1);
  await page.clock.fastForward(24 * 60 * 60 * 1000);
  await expect.poll(() => authChecks).toBeGreaterThan(initialChecks);
  await expect(page.getByLabel("Điểm đến")).toBeVisible();
});

test("primary sign-in action is visible in the first phone viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const primaryAction = page.getByRole("button", { name: "Tiếp tục với Google" });
  await expect(primaryAction).toBeVisible();
  const bounds = await primaryAction.boundingBox();
  expect(bounds).not.toBeNull();
  expect(bounds!.y + bounds!.height).toBeLessThanOrEqual(844);
  expect(await page.getByRole("button", { name: "Chuyển sang tiếng Anh" }).evaluate((button) => button.getBoundingClientRect().height)).toBeGreaterThanOrEqual(44);
});

test("public guide fits the viewport and respects reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(page.locator("#how-to-use h3")).toHaveCount(5);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expect(page.locator(".guide-art-mark").first()).toHaveCSS("animation-name", "none");
});

test("theme toggle follows system preference, persists, and stays responsive", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium", "One browser project checks all target widths");
  await page.addInitScript(() => localStorage.removeItem("gtp-theme"));
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const toggle = page.getByRole("button", { name: "Bật giao diện sáng" });
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(toggle).toBeVisible();
  const darkSurface = await page.locator(".departure-card").evaluate((element) => getComputedStyle(element).backgroundColor);
  expect(darkSurface).toBe("rgb(23, 35, 55)");
  expect(await toggle.evaluate((element) => element.getBoundingClientRect().height)).toBeGreaterThanOrEqual(44);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);

  await toggle.click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(page.getByRole("button", { name: "Bật giao diện tối" })).toBeVisible();
  expect(await page.evaluate(() => localStorage.getItem("gtp-theme"))).toBe("light");

  for (const width of [390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.getByRole("button", { name: "Bật giao diện tối" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: testInfo.outputPath(`landing-dark-${width}.png`), fullPage: true });
    await page.getByRole("button", { name: "Bật giao diện sáng" }).click();
  }
});

test("guide motion stays optional and reverses without hiding content", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium", "Desktop hover is checked once");
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/");
  const card = page.locator("#how-to-use .guide-step").first();
  await card.scrollIntoViewIfNeeded();
  await expect(card).toBeVisible();
  await expect(card).toHaveCSS("animation-name", "rise");
  await expect(card).toHaveCSS("animation-duration", "0.7s");
  await expect(card).toHaveCSS("transition-duration", "0.32s, 0.32s, 0.32s");
  await expect(card.locator(".guide-art-mark").first()).toHaveCSS("transition-duration", "0.32s");
  await expect(page.getByRole("button", { name: "Bật giao diện tối" })).toHaveCSS("transition-duration", "0.22s");
  await expect(card.getByRole("heading", { name: "Dùng thử hoặc đăng nhập" })).toBeVisible();
  await card.hover();
  await expect.poll(() => card.evaluate((element) => getComputedStyle(element).transform)).not.toBe("none");
  await page.mouse.move(0, 0);
  await expect.poll(() => card.evaluate((element) => getComputedStyle(element).transform)).toBe("none");

  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(card).toHaveCSS("animation-name", "none");
  await expect(card).toHaveCSS("transition-duration", "0s");
  await expect(page.getByRole("button", { name: "Bật giao diện tối" })).toHaveCSS("transition-duration", "0s");
  await expect(card.getByText(/Tạo lịch trình xem trước không cần tài khoản/)).toBeVisible();
  await expect(page.locator("#how-to-use .guide-step")).toHaveCount(5);
});

test("public landing layout at phone, tablet and desktop widths", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium", "One browser project captures all target widths");
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const width of [390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await page.evaluate(() => document.fonts.ready.then(() => undefined));
    const flowItems = page.locator("#how-to-use .guide-flow-item");
    await expect(flowItems).toHaveCount(5);
    await expect(page.locator("#how-to-use .guide-flow-node")).toHaveText(["01", "02", "03", "04", "05"]);
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    const nodes = await page.locator("#how-to-use .guide-flow-node").all();
    const cards = await page.locator("#how-to-use .guide-step").all();
    const nodePositions = await Promise.all(nodes.map((node) => node.boundingBox()));
    const cardPositions = await Promise.all(cards.map((card) => card.boundingBox()));
    for (let index = 0; index < 5; index += 1) {
      const node = nodePositions[index]!;
      const card = cardPositions[index]!;
      expect(node).not.toBeNull();
      expect(card).not.toBeNull();
      expect(node.x + node.width).toBeLessThanOrEqual(width);
      expect(card.x + card.width).toBeLessThanOrEqual(width);
      if (index > 0) expect(node.y).toBeGreaterThan(nodePositions[index - 1]!.y);
      if (width < 768 || index % 2 === 1) {
        expect(card.x).toBeGreaterThan(node.x);
      } else {
        expect(card.x + card.width).toBeLessThan(node.x + node.width);
      }
    }
    const illustrations = page.locator("#how-to-use .guide-landscape");
    await expect(illustrations).toHaveCount(5);
    await expect(page.locator("#how-to-use .guide-step-terrain")).toHaveCount(5);
    for (const [index, illustration] of (await illustrations.all()).entries()) {
      await expect(illustration).toHaveAttribute("aria-hidden", "true");
      await expect(illustration).toHaveCSS("pointer-events", "none");
      if (width < 768) {
        await expect(illustration).toBeHidden();
        continue;
      }
      const art = await illustration.boundingBox();
      const card = cardPositions[index]!;
      const node = nodePositions[index]!;
      expect(art).not.toBeNull();
      expect(art!.width).toBeGreaterThan(100);
      expect(art!.x).toBeGreaterThanOrEqual(0);
      expect(art!.x + art!.width).toBeLessThanOrEqual(width);
      expect(art!.y).toBeGreaterThanOrEqual(card.y - 1);
      expect(art!.y + art!.height).toBeLessThanOrEqual(card.y + card.height + 1);
      if (index % 2 === 0) {
        expect(art!.x).toBeGreaterThan(node.x + node.width);
      } else {
        expect(art!.x + art!.width).toBeLessThan(node.x);
      }
    }
    const routes = page.locator("#how-to-use .guide-flow-route");
    await expect(routes).toHaveCount(4);
    const route = routes.first().locator("path");
    await expect(route).toHaveAttribute("d", /C.*S/);
    await expect(route).toHaveCSS("stroke-dasharray", "7px, 9px");
    await expect(page.getByRole("link", { name: "Bắt đầu lập lịch" })).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "Bắt đầu lập lịch" })).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath(`landing-${width}.png`), fullPage: true });
  }
});

test("English guide stays readable without a repeat planning action", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium", "One browser project captures all target widths");
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const width of [390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await page.getByRole("button", { name: "Chuyển sang tiếng Anh" }).click();
    await expect(page.locator("#how-to-use h3")).toHaveText([
      "Preview or sign in", "Enter your trip", "Review the itinerary", "Adjust through chat", "Save when ready",
    ]);
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await expect(page.getByRole("link", { name: "Start planning" })).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "Start planning" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Continue with Google" })).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath(`landing-en-flow-${width}.png`), fullPage: true });
  }
});
