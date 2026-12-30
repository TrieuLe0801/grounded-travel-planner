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
  await expect(form.getByText("6/6 ngày", { exact: true })).toBeVisible();
  await expect(page.locator("#day-count")).toHaveValue("6");
  const submit = page.locator("form.departure-form").getByRole("button", { name: "Tạo lịch trình", exact: true });
  await expect(submit).toBeEnabled();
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

test("warns before submit if total days are reduced below the allocation", async ({ page }) => {
  const sent: unknown[] = [];
  await page.route("**/api/turns", (route) => {
    sent.push(route.request().postDataJSON().request);
    return route.fulfill({ json: { accepted: true } });
  });
  await page.goto("/");
  const form = page.locator("form.departure-form");
  const days = form.locator("#day-count");
  await days.selectOption("7");
  await form.locator("#destination").fill("Hà Nội → Ninh Bình → Đà Nẵng");
  await form.getByRole("button", { name: "Xem phân bổ ngày" }).click();
  const allocation = form.getByRole("group", { name: "Xác nhận tuyến và số ngày" });
  const submit = form.getByRole("button", { name: "Tạo lịch trình", exact: true });

  await days.selectOption("6");
  await expect(form.getByText("Đã chia 7 ngày, vượt tổng 6 ngày. Hãy tăng tổng ngày hoặc giảm số ngày ở các điểm đến.")).toBeVisible();
  await expect(submit).toBeDisabled();
  await allocation.getByRole("textbox", { name: "Điểm đến 2" }).fill("Ninh Bình, Việt Nam");
  await expect(days).toHaveValue("6");
  await form.evaluate((element: HTMLFormElement) => element.requestSubmit());
  expect(sent).toEqual([]);

  await allocation.getByRole("combobox", { name: "Số ngày 1", exact: true }).selectOption("2");
  await expect(form.locator("#route-days-warning")).toBeEmpty();
  await expect(submit).toBeEnabled();
  await submit.click();
  await expect.poll(() => sent).toEqual([expect.objectContaining({ day_count: 6 })]);
});

test("updates the total on add and remove and warns above the trip limit", async ({ page }) => {
  await page.goto("/");
  const form = page.locator("form.departure-form");
  const days = form.locator("#day-count");
  await days.selectOption("13");
  await form.locator("#destination").fill("Hà Nội → Ninh Bình");
  await form.getByRole("button", { name: "Xem phân bổ ngày" }).click();
  const allocation = form.getByRole("group", { name: "Xác nhận tuyến và số ngày" });
  const submit = form.getByRole("button", { name: "Tạo lịch trình", exact: true });
  await allocation.getByRole("button", { name: "Thêm điểm đến", exact: true }).click();
  await expect(days).toHaveValue("14");
  await allocation.getByRole("textbox", { name: "Điểm đến 3" }).fill("Đà Nẵng");
  await expect(submit).toBeEnabled();

  await allocation.getByRole("combobox", { name: "Số ngày 3", exact: true }).selectOption("2");
  await expect(days).toHaveValue("14");
  await expect(form.getByText("Đã chia 15 ngày, vượt giới hạn 14 ngày mỗi chuyến. Hãy giảm số ngày ở các điểm đến.")).toBeVisible();
  await expect(submit).toBeDisabled();

  await allocation.getByRole("button", { name: "Bỏ 3", exact: true }).click();
  await expect(days).toHaveValue("13");
  await expect(form.locator("#route-days-warning")).toBeEmpty();
  await expect(submit).toBeEnabled();
});

test("explains the three-day guest limit in English", async ({ page }) => {
  await page.route("**/api/auth/me", (route) => route.fulfill({ json: { authenticated: false } }));
  await page.route("**/api/session/language", (route) => route.fulfill({
    json: { language: "en", plan: null, pending: false, response: null, conversation: [] },
  }));
  await page.goto("/");
  await page.getByRole("button", { name: /Chuyển sang tiếng Anh|Switch to English/ }).click();
  await page.getByRole("button", { name: "Try without an account" }).click();
  const form = page.locator("form.departure-form");
  await form.locator("#destination").fill("Hà Nội → Ninh Bình");
  await form.getByRole("button", { name: "Review day allocation" }).click();
  const allocation = form.getByRole("group", { name: "Confirm route and days" });
  const days = form.locator("#day-count");
  const submit = form.getByRole("button", { name: "Create itinerary", exact: true });
  await allocation.getByRole("combobox", { name: "Days 1", exact: true }).selectOption("3");
  await expect(days).toHaveValue("3");
  await expect(form.getByText(/You’ve allocated 4 days, exceeding the 3-day trip limit/)).toBeVisible();
  await expect(submit).toBeDisabled();
  await allocation.getByRole("combobox", { name: "Days 1", exact: true }).selectOption("2");
  await expect(form.locator("#route-days-warning")).toBeEmpty();
  await expect(submit).toBeEnabled();
});

test("keeps route controls and the warning readable on narrow screens in both themes", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.emulateMedia({ colorScheme: "dark" });
  await page.clock.setFixedTime(new Date("2026-12-20T03:00:00Z"));
  await page.goto("/");
  const form = page.locator("form.departure-form");
  await form.locator("#day-count").selectOption("7");
  await form.locator("#destination").fill("Hà Nội → Ninh Bình → Thành phố Hồ Chí Minh");
  await form.getByRole("button", { name: "Xem phân bổ ngày" }).click();
  const allocation = form.getByRole("group", { name: "Xác nhận tuyến và số ngày" });
  const row = allocation.getByRole("listitem").last();
  const order = row.getByRole("button", { name: "Lên 3", exact: true });
  await expect(row.getByRole("textbox", { name: "Điểm đến 3", exact: true }))
    .toHaveValue("Thành phố Hồ Chí Minh");
  await expect(row).toContainText(/25\s*–\s*26 thg 12/);
  const target = await order.boundingBox();
  expect(target?.width ?? 0).toBeGreaterThanOrEqual(44);
  expect(target?.height ?? 0).toBeGreaterThanOrEqual(44);
  const allocationBox = await allocation.boundingBox();
  expect(target!.x + target!.width).toBeLessThanOrEqual(allocationBox!.x + allocationBox!.width);
  await order.focus();
  await expect(order).toBeFocused();

  await form.locator("#day-count").selectOption("6");
  const warning = form.locator("#route-days-warning");
  const submit = form.getByRole("button", { name: "Tạo lịch trình", exact: true });
  for (const colorScheme of ["dark", "light"] as const) {
    if (colorScheme === "light") await page.getByRole("button", { name: "Bật giao diện sáng" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", colorScheme);
    await expect(warning).toContainText("Đã chia 7 ngày, vượt tổng 6 ngày");
    await expect(submit).toBeDisabled();
    const warningBox = await warning.boundingBox();
    const submitBox = await submit.boundingBox();
    expect(warningBox!.y + warningBox!.height).toBeLessThanOrEqual(submitBox!.y);
    await expect(form).toHaveJSProperty("scrollWidth", await form.evaluate((element) => element.clientWidth));
  }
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
  code: "itinerary_day_missing",
  message: `Ngày ${day}: chưa có điểm tham quan có nguồn.`,
}));
const rejection = "Chưa tạo được lịch trình đủ nguồn cho các ngày bên dưới. Lịch trình hiện tại được giữ nguyên.";

for (const [dayCount, rejected] of [[8, false], [8, true], [9, false], [9, true]] as const) {
  const longRoute = dayCount === 9;
  const routeStops = longRoute ? eightDayRoute.map((stop, index) => index === 3 ? { ...stop, days: 3 } : stop) : eightDayRoute;
  const tripStops = longRoute ? [...stops, ["Nha Trang", "Viện Hải dương học", "National Oceanographic Museum"]] : stops;
  const tripPlan = {
    ...fixturePlan,
    day_count: dayCount,
    route_stops: routeStops,
    entries: (longRoute ? [...fixturePlan.entries, {
      ...fixturePlan.entries[7],
      id: "fixture-stop-9",
      day_index: 9,
      place: {
        ...fixturePlan.entries[7].place,
        name: tripStops[8][1],
        source_references: [{ title: tripStops[8][2], url: "https://citedtrip-fixture.example/9" }],
      },
    }] : fixturePlan.entries).map((entry) => entry.day_index === 4 ? {
      ...entry,
      place: {
        ...entry.place,
        source_references: [...entry.place.source_references, {
          title: "Hướng dẫn du lịch chung",
          url: "https://citedtrip-fixture.example/general",
        }],
      },
    } : entry),
  };
  const issues = longRoute ? [{
    code: "confirmed_route_day_mismatch",
    message: "Ngày 1: cần điểm tham quan có nguồn tại Hà Nội.",
  }] : sourceIssues;
  const failure = longRoute
    ? "Chưa tạo được lịch trình đủ nguồn cho các ngày bên dưới. Lịch trình hiện tại được giữ nguyên."
    : rejection;
  test(`${dayCount}-day route ${rejected ? "reports all source issues without replacing the current trip" : "commits the itinerary with every day sourced"}`, async ({ page }) => {
    await page.clock.setFixedTime(new Date("2026-12-19T12:00:00Z"));
    const duplicateKeys: string[] = [];
    page.on("console", (message) => {
      if (/same key.*itinerary_day_missing/.test(message.text())) duplicateKeys.push(message.text());
    });

    let phase: "idle" | "queued" | "done" = "idle";
    const sends: unknown[] = [];
    const csrfHeaders: (string | undefined)[] = [];
    let resets = 0;
    await page.unroute("**/api/session");
    await page.route("**/api/session", (route) => route.fulfill({
      json: {
        language: "vi", conversation: [], visuals_by_entry: {},
        plan: rejected ? previousPlan : phase === "done" ? tripPlan : null,
        pending: phase === "queued",
        progress: phase === "queued" ? { stage: "queued", percent: 10 } : null,
        response: phase !== "done" ? null : rejected ? {
          status: "rejected", message: failure, validation_issues: issues,
        } : {
          status: "committed", message: "Đã áp dụng lịch trình.", validation_issues: [],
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
    if (rejected) {
      await expect(page.getByRole("heading", { name: "Đại Nội Huế" })).toBeVisible();
      if (page.viewportSize()!.width < 640)
        await page.getByRole("button", { name: "Sửa thông tin chuyến đi" }).click();
    }
    await form.locator("#day-count").selectOption(String(dayCount));
    await form.locator("#destination").fill(eightDayRoute.map(({ location }) => location).join(", "));
    await form.getByRole("button", { name: "Xem phân bổ ngày" }).click();

    const allocation = form.getByRole("group", { name: "Xác nhận tuyến và số ngày" });
    const submit = form.getByRole("button", { name: rejected ? "Tạo chuyến đi mới" : "Tạo lịch trình", exact: true });
    expect(sends).toEqual([]);
    await allocation.getByRole("combobox", { name: "Số ngày 1", exact: true }).selectOption("1");
    await expect(submit).toBeEnabled();
    await allocation.getByRole("combobox", { name: "Số ngày 3", exact: true }).selectOption("3");
    if (longRoute) await allocation.getByRole("combobox", { name: "Số ngày 4", exact: true }).selectOption("3");
    await expect(allocation.getByText(`${dayCount}/${dayCount} ngày`, { exact: true })).toBeVisible();
    if (rejected) page.once("dialog", (dialog) => dialog.accept());
    await submit.click();

    await expect(page.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "10");
    expect(sends).toEqual([{ destination: reviewedDestination, start_date: startDate, day_count: dayCount, route_stops: routeStops }]);
    expect(csrfHeaders).toEqual(["fixture-csrf"]);
    expect(resets).toBe(0);
    phase = "done";

    const result = page.locator(".planner-turn-status").first();
    if (rejected) {
      await expect(result.getByText("Chưa áp dụng thay đổi", { exact: true })).toBeVisible();
      await expect(result.getByText(failure, { exact: true })).toBeVisible();
      for (const { message } of issues) await expect(result.getByText(message, { exact: true })).toHaveCount(1);
      await expect(page.getByRole("heading", { name: "Đại Nội Huế" })).toBeVisible();
      await expect(page.locator("#itinerary-day-8")).toHaveCount(0);
      expect(duplicateKeys).toEqual([]);
      if (longRoute) {
        await expect(result.getByText(/The itinerary does not represent/)).toHaveCount(0);
        await expect(result.getByText(/Ngày 1:/)).toHaveCount(1);
      }
    } else {
      await expect(result.getByText("Đã cập nhật lịch trình", { exact: true })).toBeVisible();
      for (const [index, [, name, title]] of tripStops.entries()) {
        const day = page.locator(`#itinerary-day-${index + 1}`);
        await expect(day.getByRole("heading", { name, exact: true })).toBeVisible();
        const sources = day.locator("details.journey-sources");
        await expect(sources).toHaveCount(1);
        await expect(sources.locator("summary")).toContainText(index === 3 ? "(2)" : "(1)");
        await expect(sources).not.toHaveAttribute("open", "");
        await sources.locator("summary").click();
        const source = sources.getByRole("link", { name: title, exact: true });
        await expect(source).toBeVisible();
        await expect(source).toHaveAttribute(
          "href", `https://citedtrip-fixture.example/${index + 1}`,
        );
        if (index === 3) {
          await expect(sources.getByRole("link", { name: new RegExp(`${title}|Hướng dẫn du lịch chung`) }))
            .toHaveText([title, "Hướng dẫn du lịch chung"]);
          const general = sources.getByRole("link", { name: "Hướng dẫn du lịch chung", exact: true });
          await expect(general).toBeVisible();
          await expect(general).toHaveAttribute("href", "https://citedtrip-fixture.example/general");
        }
      }
    }
  });
}
