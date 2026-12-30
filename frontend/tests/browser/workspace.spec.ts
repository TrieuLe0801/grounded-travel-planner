import { expect, test, type Page } from "@playwright/test";


async function openMobileTripEditor(page: Page) {
  if (page.viewportSize()!.width < 640)
    await page.getByRole("button", { name: /Sửa thông tin chuyến đi|Edit trip details/ }).click();
}

const plan = {
  plan_id: "plan-hanoi",
  destination: "Hà Nội",
  start_date: "2026-12-01",
  day_count: 1,
  revision: 1,
  summary: "Một ngày tham quan trung tâm thành phố.",
  entries: [{
    id: "stop-1",
    day_index: 1,
    start_time: "09:00",
    end_time: "10:30",
    place: {
      name: "Văn Miếu",
      description: "Điểm tham quan văn hóa.",
      visit_minutes_estimate: 90,
      travel_minutes_estimate: 20,
      opening_hours_verified: false,
      source_references: [{ title: "Nguồn kiểm thử", url: "https://example.com/source" }],
    },
  }],
};
const photo = {
  image_url: "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='320' height='180'%3E%3Crect width='320' height='180' fill='%23dbeafe'/%3E%3C/svg%3E",
  image_page_url: "https://example.com/photo",
  image_alt: "Ảnh kiểm thử Văn Miếu",
  image_credit: "Test creator",
  image_license: "CC BY 4.0",
};
const modelSettings = {
  coordinator: { provider: "openai", model: "coordinator-model", system_prompt: "", temperature: 1, top_p: 1, max_output_tokens: 2048 },
  planner: { provider: "openai", model: "planner-model", system_prompt: "", temperature: 1, top_p: 1, max_output_tokens: 8192 },
  chat: { provider: "ollama", model: "chat-model", system_prompt: "", temperature: 0.7, top_p: 0.9, max_output_tokens: 2048 },
};

async function openStopSources(scope: Page | ReturnType<Page["locator"]>) {
  const details = scope.locator("details.journey-sources").first();
  if (!(await details.evaluate((node) => (node as HTMLDetailsElement).open))) {
    await details.locator("summary").click();
  }
}

async function mockWorkspace(page: Page, options: { withPlan?: boolean; admin?: boolean; language?: "vi" | "en"; dayCount?: number; withPhoto?: boolean; withoutSources?: boolean; pending?: boolean; destination?: string } = {}) {
  const language = options.language ?? "vi";
  const session = {
    language,
    plan: options.withPlan ? {
      ...plan,
      destination: options.destination ?? plan.destination,
      day_count: options.dayCount ?? plan.day_count,
      entries: options.withoutSources
        ? plan.entries.map((entry) => ({ ...entry, place: { ...entry.place, source_references: [] } }))
        : plan.entries,
    } : null,
    pending: options.pending ?? false,
    response: null,
    conversation: [],
    visuals_by_entry: options.withPlan && options.withPhoto !== false ? { "stop-1": photo } : {},
  };
  await page.route("**/api/auth/me", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({
      authenticated: true,
      user_id: "test-user",
      email: "traveler@example.com",
      csrf_token: "test-csrf",
      access_status: "active",
      is_admin: options.admin ?? false,
      login_methods: ["google"],
    }),
  }));
  await page.route("**/api/session", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify(session) }));
  await page.route("**/api/weather?*", (route) => route.fulfill({
    json: { status: "disabled", days: {} },
  }));
  await page.route("**/api/saved-tours?*", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({ items: [{
      id: "saved-1", title: "Hà Nội một ngày", destination: "Hà Nội",
      start_date: plan.start_date, day_count: 1, revision: 1,
      saved_at: "2026-11-19T08:00:00Z",
    }], has_more: false, next_cursor: null }),
  }));
  await page.route("**/api/admin/users?*", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({ items: [{
      id: "other-user", email: "other@example.com", created_at: "2026-11-18T08:00:00Z",
      access_status: "active", is_admin: false, input_tokens: 12,
      output_tokens: 6, estimated_cost_usd: null,
    }], usage_available: true, has_more: false, next_cursor: null }),
  }));
  await page.route("**/api/admin/model-settings", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({ revision: 3, settings: modelSettings }),
  }));
}

for (const language of ["vi", "en"] as const) {
  for (const theme of ["light", "dark"] as const) {
    test(`day anchors and stop drafts use the committed plan (${language}, ${theme})`, async ({ page }) => {
      await page.addInitScript((value) => localStorage.setItem("gtp-theme", value), theme);
      await mockWorkspace(page, { withPlan: true, language });
      const committed = { ...plan, day_count: 2, route_stops: [{ location: "Hà Nội", days: 1 }, { location: "Huế", days: 1 }] };
      await page.route("**/api/session", (route) => route.fulfill({ json: {
        language, plan: committed, pending: false, response: null, conversation: [], visuals_by_entry: {},
      }}));
      let sends = 0;
      await page.route("**/api/turns", (route) => {
        sends += 1;
        return route.fulfill({ json: { accepted: true } });
      });
      await page.goto("/");
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      const firstDay = page.locator('a[href="#itinerary-day-1"]');
      const secondDay = page.locator('a[href="#itinerary-day-2"]');
      await expect(firstDay).toHaveAttribute("aria-current", "location");
      await expect(secondDay).toContainText("Huế");
      await expect(secondDay.locator("time")).toHaveAttribute("datetime", "2026-12-02");
      await secondDay.focus();
      await secondDay.press("Enter");
      await expect(page).toHaveURL(/#itinerary-day-2$/);
      await expect(secondDay).toHaveAttribute("aria-current", "location");
      const source = page.locator("details.journey-sources").first();
      await expect(source.locator("summary")).toContainText("(1)");
      await expect(source).not.toHaveAttribute("open", "");
      await openStopSources(page);
      await expect(source.getByRole("link")).toHaveAttribute("href", "https://example.com/source");
      await page.getByRole("button", { name: language === "vi" ? "Đổi giờ" : "Change time", exact: true }).click();
      await expect(page.locator("#chat-widget-input")).toHaveValue(/Văn Miếu.*09:00–10:30/);
      expect(sends).toBe(0);
    });
  }
}

for (const language of ["vi", "en"] as const) {
  test(`single destination without explicit city uses date-only navigation (${language})`, async ({ page }) => {
    await mockWorkspace(page, { withPlan: true, language });
    const committed = { ...plan, destination: "Huế", day_count: 2, route_stops: null,
      entries: [{ ...plan.entries[0], city: null }, { ...plan.entries[0], id: "stop-2", day_index: 2, city: null }] };
    await page.route("**/api/session", (route) => route.fulfill({ json: {
      language, plan: committed, pending: false, response: null, conversation: [], visuals_by_entry: {},
    }}));
    await page.goto("/");
    for (const day of [1, 2]) {
      const link = page.locator(`a[href="#itinerary-day-${day}"]`);
      await expect(link.locator("time")).toHaveAttribute("datetime", `2026-12-0${day}`);
      await expect(link.locator(".text-xs")).toHaveText(await link.locator("time").innerText());
    }
  });

  test(`legacy route labels only unambiguous committed stop cities (${language})`, async ({ page }) => {
    await mockWorkspace(page, { withPlan: true, language });
    const legacy = { ...plan, destination: "Huế → Đà Nẵng", day_count: 4, route_stops: null,
      entries: [
        { ...plan.entries[0], city: "Huế" },
        { ...plan.entries[0], id: "stop-2", day_index: 2, city: null },
        { ...plan.entries[0], id: "stop-3", day_index: 3, city: "Huế" },
        { ...plan.entries[0], id: "stop-4", day_index: 3, city: "Đà Nẵng" },
        { ...plan.entries[0], id: "stop-5", day_index: 4, city: "Huế" },
        { ...plan.entries[0], id: "stop-6", day_index: 4, city: null },
      ] };
    await page.route("**/api/session", (route) => route.fulfill({ json: {
      language, plan: legacy, pending: false, response: null, conversation: [], visuals_by_entry: {},
    }}));
    await page.goto("/");
    await expect(page.locator('a[href="#itinerary-day-1"]')).toContainText("Huế");
    for (const day of [2, 3, 4]) {
      const link = page.locator(`a[href="#itinerary-day-${day}"]`);
      await expect(link.locator(".text-xs")).toHaveText(await link.locator("time").innerText());
    }
  });
}

test("saved tour copy confirms replacement and does not submit an AI turn", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, language: "en" });
  await page.route("**/api/saved-tours/saved-1", (route) => route.fulfill({ json: {
    id: "saved-1", title: "Hà Nội một ngày", destination: "Hà Nội",
    start_date: plan.start_date, day_count: 1, revision: 1,
    saved_at: "2026-11-19T08:00:00Z", plan, visuals_by_entry: {},
  }}));
  let copies = 0;
  let turns = 0;
  await page.route("**/api/turns", (route) => {
    turns += 1;
    return route.fulfill({ json: { accepted: true } });
  });
  await page.route("**/api/saved-tours/saved-1/editable-copy", (route) => {
    copies += 1;
    expect(route.request().headers()["x-csrf-token"]).toBe("test-csrf");
    expect(route.request().postDataJSON()).toEqual({ current_plan_id: "plan-hanoi", current_revision: 1 });
    return route.fulfill({ json: {
      language: "en", plan: { ...plan, plan_id: "copied-plan", destination: "Hà Nội copy" },
      pending: false, response: null, conversation: [], visuals_by_entry: {},
    }});
  });
  await page.goto("/?view=saved");
  await page.getByRole("button", { name: /^Hà Nội một ngày/ }).click();
  const copy = page.getByRole("button", { name: "Create editable copy" });
  page.once("dialog", (dialog) => dialog.dismiss());
  await copy.click();
  expect(copies).toBe(0);
  page.once("dialog", (dialog) => dialog.accept());
  await copy.click();
  await expect(page.getByRole("heading", { name: "Hà Nội copy" })).toBeVisible();
  expect(copies).toBe(1);
  expect(turns).toBe(0);
});

test("chat entrance uses gentle motion and removes it for reduced motion", async ({ page }) => {
  await mockWorkspace(page);
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/");
  await page.getByRole("button", { name: "Mở cửa sổ chat" }).click();
  const panel = page.getByRole("dialog", { name: "Trợ lý hành trình" });
  await expect(panel).toBeVisible();
  await expect(panel).toHaveCSS("animation-duration", "0.38s");
  await expect(page.getByRole("textbox", { name: "Yêu cầu thay đổi lịch trình" })).toBeFocused();
  await panel.getByRole("button", { name: "Đóng cửa sổ chat" }).click();
  await expect(panel).toBeHidden();
  await expect(page.getByRole("button", { name: "Mở cửa sổ chat" })).toBeFocused();

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.getByRole("button", { name: "Mở cửa sổ chat" }).click();
  await expect(panel).toBeVisible();
  await expect(panel).toHaveCSS("animation-name", "none");
  await expect(panel).toHaveCSS("animation-duration", "0s");
  await expect(page.getByRole("textbox", { name: "Yêu cầu thay đổi lịch trình" })).toBeFocused();
});

test("dark theme keeps itinerary content readable at phone, tablet, and desktop widths", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium", "One browser project checks all target widths");
  await mockWorkspace(page, { withPlan: true });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: "Bật giao diện tối" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.getByRole("heading", { name: "Hà Nội" })).toBeVisible();
  await expect(page.getByText("Văn Miếu", { exact: true })).toBeVisible();
  await openStopSources(page);
  await expect(page.getByRole("link", { name: /Nguồn kiểm thử/ })).toBeVisible();
  const cover = page.locator(".journey-cover");
  await expect(cover).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
  expect(await cover.evaluate((element) => getComputedStyle(element).backgroundImage)).toContain("rgb(25, 40, 61)");

  for (const width of [390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await expect(page.getByText("Văn Miếu", { exact: true })).toBeVisible();
    await page.screenshot({ path: testInfo.outputPath(`workspace-dark-${width}.png`), fullPage: true });
  }
});

test("authenticated planner accepts ordinary chat before a plan", async ({ page }) => {
  await mockWorkspace(page);
  await page.route("**/api/turns", (route) => route.fulfill({ contentType: "application/json", body: '{"accepted":true}' }));
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Lập lịch tham quan/ })).toBeVisible();
  await expect(page.getByLabel("Điểm đến")).toBeEnabled();
  await page.getByRole("button", { name: "Mở cửa sổ chat" }).click();
  await expect(page.getByText("Bạn có thể hỏi về chuyến đi ngay.", { exact: false })).toBeVisible();
  const request = page.waitForRequest((candidate) => candidate.url().endsWith("/api/turns") && candidate.method() === "POST");
  await page.getByRole("textbox", { name: "Yêu cầu thay đổi lịch trình" }).fill("Gợi ý cách đi lại trong thành phố?");
  const mobile = page.viewportSize()!.width < 768;
  const launcher = page.locator("button.fixed[aria-controls='chat-panel']");
  const send = page.getByRole("button", { name: "Gửi" });
  if (mobile) await expect(launcher).toBeHidden();
  await expect.poll(() => send.evaluate((button) => {
    const bounds = button.getBoundingClientRect();
    return button.contains(document.elementFromPoint(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2));
  })).toBe(true);
  await send.click();
  expect((await request).postDataJSON()).toEqual({ message: "Gợi ý cách đi lại trong thành phố?" });
  await page.locator("#chat-panel").getByRole("button", { name: "Đóng cửa sổ chat" }).click();
  await expect(page.locator("#chat-panel")).toHaveCount(0);
  if (mobile) {
    await expect(launcher).toBeVisible();
    await expect(launcher).toBeFocused();
  }
});

test("chat shows the returned status and explanation while preserving rejected plans", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true });
  let session = {
    language: "vi",
    plan,
    pending: false,
    response: null as null | { status: string; message: string; validation_issues: { code: string; message: string }[] },
    conversation: [] as { role: "user" | "assistant"; content: string }[],
  };
  await page.unroute("**/api/session");
  await page.route("**/api/session", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify(session) }));
  await page.route("**/api/turns", async (route) => {
    const request = route.request().postDataJSON();
    const explanation = "Không thể áp dụng thay đổi vì thiếu nguồn cho điểm dừng mới.";
    session = {
      ...session,
      response: { status: "rejected", message: explanation, validation_issues: [{ code: "missing_source", message: explanation }] },
      conversation: [...session.conversation, { role: "user", content: request.message }, { role: "assistant", content: explanation }],
    };
    await route.fulfill({ contentType: "application/json", body: '{"accepted":true}' });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Mở cửa sổ chat" }).click();
  await page.getByRole("textbox", { name: "Yêu cầu thay đổi lịch trình" }).fill("Thêm một điểm mới.");
  await page.getByRole("button", { name: "Gửi" }).click();
  const rejectedReply = page.locator("#chat-panel").getByText("Không thể áp dụng thay đổi vì thiếu nguồn cho điểm dừng mới.").last();
  await expect(rejectedReply).toBeVisible();
  await expect(page.locator("#chat-panel").getByText("Chưa áp dụng thay đổi", { exact: true })).toBeVisible();
  await expect(page.locator("#chat-panel").getByRole("status").getByText("Chưa áp dụng thay đổi", { exact: true })).toHaveClass(/chat-turn-status attention/);
  await expect(page.getByRole("heading", { name: "Văn Miếu" })).toBeVisible();
  await expect(page.getByText("v1", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Lưu tour" })).toBeVisible();
  await page.locator("#chat-panel").getByRole("button", { name: "Đóng cửa sổ chat" }).click();
  await expect(page.getByRole("status").getByText("Chưa áp dụng thay đổi", { exact: true })).toBeVisible();
  await expect(page.getByRole("status").getByText("Không thể áp dụng thay đổi vì thiếu nguồn cho điểm dừng mới.", { exact: true })).toBeVisible();
});

test("chat distinguishes unchanged and provider-error responses", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true });
  let responseStatus = "unchanged";
  let session: {
    language: string;
    plan: typeof plan;
    pending: boolean;
    response: null | { status: string; message: string; validation_issues: { code: string; message: string }[] };
    conversation: { role: "user" | "assistant"; content: string }[];
  } = { language: "vi", plan, pending: false, response: null, conversation: [] };
  await page.unroute("**/api/session");
  await page.route("**/api/session", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify(session) }));
  await page.route("**/api/turns", async (route) => {
    const message = responseStatus === "unchanged" ? "Lịch trình hiện tại đã đáp ứng yêu cầu." : "Nhà cung cấp chưa trả lời; lịch trình được giữ nguyên.";
    session = {
      ...session,
      response: { status: responseStatus, message, validation_issues: [] },
      conversation: [...session.conversation, { role: "user", content: "Hãy xem lại lịch trình." }, { role: "assistant", content: message }],
    };
    await route.fulfill({ contentType: "application/json", body: '{"accepted":true}' });
  });
  await page.goto("/");
  for (const [status, label, explanation] of [
    ["unchanged", "Lịch trình không thay đổi", "Lịch trình hiện tại đã đáp ứng yêu cầu."],
    ["provider_error", "Cần thử lại sau", "Nhà cung cấp chưa trả lời; lịch trình được giữ nguyên."],
  ] as const) {
    responseStatus = status;
    session = { language: "vi", plan, pending: false, response: null, conversation: [] };
    if (page.url() !== "http://127.0.0.1:4173/") await page.goto("/");
    await page.getByRole("button", { name: "Mở cửa sổ chat" }).click();
    await page.getByRole("textbox", { name: "Yêu cầu thay đổi lịch trình" }).fill("Hãy xem lại lịch trình.");
    await page.getByRole("button", { name: "Gửi" }).click();
    await expect(page.locator("#chat-panel").getByText(label, { exact: true })).toBeVisible();
    await expect(page.locator("#chat-panel").getByText(explanation, { exact: true })).toBeVisible();
    await page.locator("#chat-panel").getByRole("button", { name: "Đóng cửa sổ chat" }).click();
  }
});

test("create, review a committed chat edit, and explicitly save its source-preserving snapshot", async ({ page }) => {
  await mockWorkspace(page);
  const revisedPlan = { ...plan, revision: 2, summary: "Lịch trình đã được điều chỉnh." };
  let session = {
    language: "vi",
    plan: null as typeof plan | null,
    pending: false,
    response: null as null | { status: string; message: string; validation_issues: { code: string; message: string }[] },
    conversation: [] as { role: "user" | "assistant"; content: string }[],
  };
  const saved = {
    id: "saved-review-loop",
    title: "Hà Nội một ngày",
    destination: revisedPlan.destination,
    start_date: revisedPlan.start_date,
    day_count: revisedPlan.day_count,
    revision: revisedPlan.revision,
    saved_at: "2026-12-11T08:00:00Z",
    plan: revisedPlan,
    visuals_by_entry: {},
  };
  await page.unroute("**/api/session");
  await page.route("**/api/session", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify(session) }));
  await page.route("**/api/turns", async (route) => {
    const request = route.request().postDataJSON();
    const editing = !request.request;
    const committedPlan = editing ? revisedPlan : plan;
    const message = editing ? "Đã đổi thứ tự điểm dừng theo yêu cầu." : "Đã tạo lịch trình có nguồn tham khảo.";
    session = {
      language: "vi",
      plan: committedPlan,
      pending: false,
      response: { status: "committed", message, validation_issues: [] },
      conversation: editing
        ? [...session.conversation, { role: "user", content: request.message }, { role: "assistant", content: message }]
        : [{ role: "assistant", content: message }],
    };
    await route.fulfill({ contentType: "application/json", body: '{"accepted":true}' });
  });
  await page.route("**/api/saved-tours", async (route) => {
    if (route.request().method() !== "POST") return route.fallback();
    expect(session.plan).toEqual(revisedPlan);
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(saved) });
  });
  await page.route("**/api/saved-tours?*", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({ items: [{ id: saved.id, title: saved.title, destination: saved.destination, start_date: saved.start_date, day_count: saved.day_count, revision: saved.revision, saved_at: saved.saved_at }], has_more: false, next_cursor: null }),
  }));
  await page.route(`**/api/saved-tours/${saved.id}`, (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify(saved) }));

  await page.goto("/");
  await page.getByLabel("Điểm đến").fill("Hà Nội");
  await page.getByRole("button", { name: "Tạo lịch trình" }).click();
  await expect(page.getByRole("heading", { name: "Hà Nội" })).toBeVisible();
  await openStopSources(page);
  await expect(page.getByRole("link", { name: /Nguồn kiểm thử/ })).toBeVisible();
  await expect(page.getByText("Lịch trình đã kiểm tra", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Mở cửa sổ chat" }).click();
  await page.getByRole("textbox", { name: "Yêu cầu thay đổi lịch trình" }).fill("Đổi thứ tự hai điểm dừng.");
  await page.getByRole("button", { name: "Gửi" }).click();
  await expect(page.getByText("v2", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Thay đổi đã áp dụng · v1 → v2" })).toBeVisible();
  await expect(page.locator("#chat-panel").getByText("Đã cập nhật lịch trình", { exact: true })).toBeVisible();
  await expect(page.locator("#chat-panel").getByRole("status").getByText("Đã cập nhật lịch trình", { exact: true })).toHaveClass(/chat-turn-status committed/);
  await openStopSources(page);
  await expect(page.getByRole("link", { name: /Nguồn kiểm thử/ })).toBeVisible();
  await expect(page.getByRole("button", { name: "Lưu tour" })).toHaveCount(1);

  await page.locator("#chat-panel").getByRole("button", { name: "Đóng cửa sổ chat" }).click();
  const saveRequest = page.waitForRequest((request) => request.url().endsWith("/api/saved-tours") && request.method() === "POST");
  await page.getByRole("button", { name: "Lưu tour" }).click();
  expect((await saveRequest).postDataJSON()).toEqual({});
  await expect(page.getByRole("status").getByText("Đã lưu tour.", { exact: false })).toBeVisible();

  await page.getByRole("button", { name: /^Tài khoản/ }).click();
  await page.getByRole("button", { name: "Tour đã lưu" }).click();
  await page.getByRole("button", { name: /^Hà Nội một ngày/ }).click();
  await openStopSources(page);
  await expect(page.getByRole("link", { name: /Nguồn kiểm thử/ })).toBeVisible();
  await expect(page.getByText("Bản lưu đã xác nhận", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Lưu tour", exact: true })).toHaveCount(0);
});

test("planner submits a fourteen-day request", async ({ page }) => {
  await mockWorkspace(page);
  await page.route("**/api/turns", (route) => route.fulfill({ contentType: "application/json", body: '{"accepted":true}' }));
  await page.goto("/");
  await page.getByLabel("Điểm đến").fill("Huế");
  await page.getByLabel("Số ngày").selectOption("14");
  const request = page.waitForRequest((candidate) => candidate.url().endsWith("/api/turns") && candidate.method() === "POST");
  await page.getByRole("button", { name: "Tạo lịch trình" }).click();
  const payload = (await request).postDataJSON();
  expect(payload.request).toMatchObject({ destination: "Huế", day_count: 14 });
  expect(payload.message).toContain("14 ngày");
});

test("trip submit action fills form width in new and revision states", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium", "One browser project checks both target widths");
  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    for (const withPlan of [false, true]) {
      await mockWorkspace(page, { withPlan });
      await page.goto("/");
      if (withPlan) await openMobileTripEditor(page);
      const form = page.locator("form.departure-form");
      const destination = (await form.getByLabel("Điểm đến").boundingBox())!;
      const action = form.getByRole("button", { name: withPlan ? "Tạo phiên bản mới" : "Tạo lịch trình" });
      const button = (await action.boundingBox())!;
      expect(Math.abs(button.x - destination.x)).toBeLessThan(1);
      expect(Math.abs(button.width - destination.width)).toBeLessThan(1);
      await expect(action).toHaveCSS("justify-content", "center");
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    }
  }
});

test("itinerary creation shows server stage percentage until completion", async ({ page }) => {
  await mockWorkspace(page);
  let phase: "idle" | "queued" | "search" | "done" = "idle";
  let language: "vi" | "en" = "vi";
  const session = () => ({
    language,
    plan: phase === "done" ? plan : null,
    pending: phase === "queued" || phase === "search",
    progress: phase === "queued"
      ? { percent: 0, stage: "queued" }
      : phase === "search"
        ? { percent: 45, stage: "tavily_tool" }
        : null,
    response: phase === "done" ? { status: "committed", message: "Done", validation_issues: [] } : null,
    conversation: [],
  });
  await page.unroute("**/api/session");
  await page.route("**/api/session", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify(session()) }));
  await page.route("**/api/session/language", (route) => {
    language = "en";
    return route.fulfill({ contentType: "application/json", body: JSON.stringify(session()) });
  });
  await page.route("**/api/turns", (route) => {
    phase = "queued";
    return route.fulfill({ contentType: "application/json", body: '{"accepted":true}' });
  });
  await page.route("**/api/visuals?*", (route) => route.fulfill({ contentType: "application/json", body: '{"visuals_by_entry":{}}' }));
  await page.goto("/");
  await page.getByLabel("Điểm đến").fill("Huế");
  await page.getByRole("button", { name: "Tạo lịch trình" }).click();
  const progress = page.getByRole("progressbar", { name: "Tiến độ xử lý lịch trình" });
  await expect(progress).toHaveAttribute("aria-valuenow", "0");
  await expect(page.getByRole("progressbar", { includeHidden: true })).toHaveCount(1);
  await expect(page.getByText("0%", { exact: true })).toBeVisible();

  phase = "search";
  await expect(progress).toHaveAttribute("aria-valuenow", "45");
  await expect(page.getByText("45%", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Chuyển sang tiếng Anh" }).click();
  await expect(page.getByRole("progressbar", { name: "Itinerary progress" })).toHaveAttribute("aria-valuenow", "45");

  phase = "done";
  await expect(page.getByRole("progressbar")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Hà Nội" })).toBeVisible();
});

test("itinerary revision shows stage percentage with prior plan until completion", async ({ page }, testInfo) => {
  await page.clock.setFixedTime(new Date("2026-11-30T12:00:00Z"));
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mockWorkspace(page, { withPlan: true });
  let phase: "idle" | "queued" | "search" | "done" = "idle";
  const session = () => ({
    language: "vi",
    plan: phase === "done" ? { ...plan, day_count: 2, revision: 2 } : plan,
    pending: phase === "queued" || phase === "search",
    progress: phase === "queued"
      ? { percent: 0, stage: "queued" }
      : phase === "search"
        ? { percent: 45, stage: "tavily_tool" }
        : null,
    response: phase === "done" ? { status: "committed", message: "Đã cập nhật lịch trình Hà Nội thành 2 ngày.", validation_issues: [] } : null,
    conversation: [],
  });
  await page.unroute("**/api/session");
  await page.route("**/api/session", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify(session()) }));
  await page.route("**/api/turns", (route) => {
    phase = "queued";
    return route.fulfill({ contentType: "application/json", body: '{"accepted":true}' });
  });
  await page.route("**/api/visuals?*", (route) => route.fulfill({ contentType: "application/json", body: '{"visuals_by_entry":{}}' }));
  await page.goto("/");
  await openMobileTripEditor(page);
  await page.evaluate(() => document.fonts.ready);
  const width = page.viewportSize()!.width;
  const mobile = width < 640;
  const desktop = width >= 1024;
  const coverTop = await page.locator(".journey-cover").evaluate((element) => element.getBoundingClientRect().top + window.scrollY);
  await page.getByLabel("Số ngày").selectOption("2");
  await page.getByRole("button", { name: "Tạo phiên bản mới" }).click();
  const progress = page.getByRole("progressbar", { name: "Tiến độ xử lý lịch trình" });
  await expect(progress).toHaveAttribute("aria-valuenow", "0");
  const progressStatus = page.getByRole("status").filter({ has: progress });
  await expect(progress).toHaveCount(1);
  if (mobile) {
    const form = page.locator("form.departure-form");
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: testInfo.outputPath("mobile-revision-queued.png") });
    await expect(form.getByRole("progressbar")).toHaveCount(0);
    await expect(form.getByRole("button", { name: "Tạo phiên bản mới" })).toBeDisabled();
    const formBox = (await form.boundingBox())!;
    const progressCard = (await progressStatus.boundingBox())!;
    const tipBox = (await page.locator(".revision-result-tip").boundingBox())!;
    expect(progressCard.y, "phone progress is below the form").toBeGreaterThan(formBox.y + formBox.height);
    expect(progressCard.y + progressCard.height, "phone progress is above the chat tip").toBeLessThanOrEqual(tipBox.y);
    expect(Math.abs(progressCard.x - formBox.x)).toBeLessThan(2);
    expect(Math.abs(progressCard.width - formBox.width), "phone progress matches the form width").toBeLessThan(2);

    // Put the progress card in the launcher's usual bottom-right slot.
    await progressStatus.evaluate((element) => {
      window.scrollBy(0, element.getBoundingClientRect().bottom - window.innerHeight + 16);
    });
    const launcher = page.getByRole("button", { name: "Mở cửa sổ chat" });
    await expect.poll(async () => {
      const card = (await progressStatus.boundingBox())!;
      const note = (await form.locator(".revision-form-note").boundingBox())!;
      const chat = (await launcher.boundingBox())!;
      return Math.max(
        ...[card, note].map((box) => Math.min(box.y + box.height, chat.y + chat.height) - Math.max(box.y, chat.y)),
      );
    }, { message: "the floating chat launcher clears progress and form guidance when scrolling" }).toBeLessThanOrEqual(0);
    await expect(launcher).toBeEnabled();
  }
  if (desktop) {
    const card = (await progressStatus.boundingBox())!;
    const tip = (await page.locator(".revision-result-tip").boundingBox())!;
    const cover = (await page.locator(".journey-cover").boundingBox())!;
    expect(card.y, "desktop progress follows the tip").toBeGreaterThanOrEqual(tip.y + tip.height);
    expect(card.y + card.height, "progress does not overlap the prior plan").toBeLessThanOrEqual(cover.y);
    expect(Math.abs(card.x - tip.x)).toBeLessThan(2);
    expect(Math.abs(card.width - tip.width)).toBeLessThan(2);
    await expect(page.locator(".revision-artwork").getByRole("progressbar")).toHaveCount(0);
    await expect(page.locator(".revision-artwork")).toBeVisible();
  } else if (!mobile) {
    const pendingCoverTop = await page.locator(".journey-cover").evaluate((element) => element.getBoundingClientRect().top + window.scrollY);
    expect(Math.abs(pendingCoverTop - coverTop), "progress must not move the current plan on tablets").toBeLessThan(2);
  }
  await expect(progressStatus.getByText("0%", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Hà Nội" })).toBeVisible();

  phase = "search";
  await expect(progress).toHaveAttribute("aria-valuenow", "45");
  await expect(progressStatus.getByText("45%", { exact: true })).toBeVisible();
  if (desktop || mobile) {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({
      path: testInfo.outputPath(mobile ? "mobile-revision-pending.png" : "desktop-revision-pending.png"),
      fullPage: desktop,
    });
  }

  phase = "done";
  await expect(progress).toHaveCount(0);
  await expect(page.getByText("v2", { exact: true })).toBeVisible();
  const result = page.getByRole("status").filter({ hasText: "Đã cập nhật lịch trình Hà Nội thành 2 ngày." });
  const tip = page.getByText(/Dùng chat để sửa điểm dừng/);
  await expect(result).toBeVisible();
  await expect(tip).toHaveCount(1);
  await expect(result.getByText(/Dùng chat để sửa điểm dừng/)).toHaveCount(0);
  const resultBox = (await result.boundingBox())!;
  const tipBox = (await tip.boundingBox())!;
  expect(tipBox.y).toBeGreaterThanOrEqual(resultBox.y + resultBox.height);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: testInfo.outputPath("revision-artwork.png"), fullPage: testInfo.project.name === "mobile-chromium" });
});

test("chat pending state does not show itinerary percentage", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, pending: true });
  await page.goto("/");
  await expect(page.getByRole("progressbar")).toHaveCount(0);
});

test("plan keeps source and estimates visible and chat offers edit examples", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true });
  await page.goto("/");
  await openMobileTripEditor(page);
  await expect(page.getByLabel("Điểm đến")).toBeVisible();
  await expect(page.getByRole("button", { name: "Tạo phiên bản mới" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Chuyến đi mới" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Văn Miếu" })).toBeVisible();
  await openStopSources(page);
  await expect(page.getByRole("link", { name: /Nguồn kiểm thử/ })).toHaveAttribute("href", "https://example.com/source");
  await expect(page.getByText(/~90/)).toBeVisible();
  await expect(page.getByText(/chưa xác minh/)).toBeVisible();
  await expect(page.getByText(/Test creator · CC BY 4.0/)).toBeVisible();
  await expect(page.getByRole("link", { name: "nguồn ảnh" })).toHaveAttribute("href", "https://example.com/photo");
  await expect(page.getByText("Lịch trình đã kiểm tra", { exact: true })).toBeVisible();
  await expect(page.getByText("Có nguồn tham khảo", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Mở cửa sổ chat" }).click();
  for (const example of [
    "Thêm một điểm tham quan vào ngày 2",
    "Bỏ một điểm dừng khỏi lịch trình",
    "Thay một điểm dừng bằng địa điểm khác",
    "Đổi thứ tự hai điểm tham quan",
    "Chuyển một điểm sang ngày 2 lúc 14:00",
    "Kéo dài hoặc rút ngắn chuyến đi một ngày",
  ]) await expect(page.getByRole("button", { name: example })).toBeVisible();
});

test("schedule status and source availability stay separate when a stop has no source", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, withPhoto: false, withoutSources: true, language: "en" });
  await page.goto("/");
  await expect(page.getByText("Schedule checked", { exact: true })).toBeVisible();
  await expect(page.getByText("No source links in this itinerary", { exact: true })).toBeVisible();
  await expect(page.getByText("No source available for this stop.", { exact: true })).toBeVisible();
  await expect(page.getByText(/Estimated visit ~90 minutes/)).toBeVisible();
  await expect(page.getByText(/Opening hours: unverified/)).toBeVisible();
  await expect(page.getByRole("link", { name: /Nguồn kiểm thử/ })).toHaveCount(0);
});

test("expanded trip editor keeps the current plan on cancelled new trip", async ({ page }, testInfo) => {
  await mockWorkspace(page, { withPlan: true });
  const calls: string[] = [];
  await page.route("**/api/session/reset", (route) => { calls.push("reset"); return route.fulfill({ status: 500 }); });
  await page.route("**/api/turns", (route) => { calls.push("turn"); return route.fulfill({ contentType: "application/json", body: '{"accepted":true}' }); });
  await page.goto("/");
  await openMobileTripEditor(page);
  const form = page.locator("form.departure-form");
  const guide = page.locator(".revision-artwork");
  await expect(form.getByText("Lịch trình hiện tại")).toBeVisible();
  await expect(form.getByText(/Giữ điểm đến để đổi ngày hoặc số ngày/)).toBeVisible();
  const map = guide.locator("svg.revision-landscape");
  const width = page.viewportSize()!.width;
  if (width < 640) {
    await expect(guide).toBeHidden();
    await expect(map).toBeHidden();
    const formBox = (await form.boundingBox())!;
    const tipBox = (await page.locator(".revision-result-tip").boundingBox())!;
    expect(tipBox.y - (formBox.y + formBox.height)).toBeLessThan(64);
  } else {
    await expect(page.getByRole("figure", { name: "Minh họa hành trình khám phá" })).toBeVisible();
    await expect(map).toBeVisible();
  }
  await expect(map).toHaveAttribute("aria-hidden", "true");
  await expect(map.locator("path[stroke-dasharray]")).toHaveCount(1);
  await expect(guide).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
  await expect(guide).toHaveCSS("background-image", "none");
  await expect(guide.locator("img")).toHaveCount(0);
  await expect(guide.getByText(/Dùng chat để sửa điểm dừng/)).toHaveCount(0);
  const formBox = (await form.boundingBox())!;
  const guideBox = (await guide.boundingBox())!;
  if (width >= 1024) {
    expect(guideBox.x).toBeGreaterThan(formBox.x + formBox.width);
    expect(Math.abs(guideBox.y - formBox.y)).toBeLessThan(2);
  } else if (width >= 640) {
    expect(guideBox.y).toBeGreaterThan(formBox.y + formBox.height);
  }
  await expect(form.getByLabel("Điểm đến")).toHaveValue("Hà Nội");
  await expect(form.getByLabel("Số ngày")).toHaveValue("1");
  expect(await form.evaluate((element) => Boolean(element.compareDocumentPosition(document.querySelector(".journey-journal")) & Node.DOCUMENT_POSITION_FOLLOWING))).toBe(true);
  await expect(page.getByRole("heading", { name: "Hà Nội" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Lưu tour" })).toBeVisible();
  const saveBox = await page.getByRole("button", { name: "Lưu tour" }).boundingBox();
  const chatBox = await page.getByRole("button", { name: "Mở cửa sổ chat" }).boundingBox();
  if (saveBox && chatBox) {
    const overlapWidth = Math.min(saveBox.x + saveBox.width, chatBox.x + chatBox.width) - Math.max(saveBox.x, chatBox.x);
    const overlapHeight = Math.min(saveBox.y + saveBox.height, chatBox.y + chatBox.height) - Math.max(saveBox.y, chatBox.y);
    expect(overlapWidth <= 0 || overlapHeight <= 0, "chat launcher must not cover save action").toBe(true);
  }
  if (testInfo.project.name === "mobile-chromium") {
    await page.getByRole("button", { name: "Lưu tour" }).evaluate((button) => button.scrollIntoView({ block: "start" }));
    await page.waitForTimeout(100);
    const scrolledSave = await page.getByRole("button", { name: "Lưu tour" }).boundingBox();
    const scrolledChat = await page.getByRole("button", { name: "Mở cửa sổ chat" }).boundingBox();
    expect(scrolledChat).not.toBeNull();
    expect(scrolledChat!.y, "chat launcher must remain in viewport").toBeGreaterThanOrEqual(0);
    if (scrolledSave && scrolledChat) {
      const overlapWidth = Math.min(scrolledSave.x + scrolledSave.width, scrolledChat.x + scrolledChat.width) - Math.max(scrolledSave.x, scrolledChat.x);
      const overlapHeight = Math.min(scrolledSave.y + scrolledSave.height, scrolledChat.y + scrolledChat.height) - Math.max(scrolledSave.y, scrolledChat.y);
      expect(overlapWidth <= 0 || overlapHeight <= 0, "chat launcher must not cover scrolled save action").toBe(true);
    }
    await page.evaluate(() => window.scrollTo(0, 0));
  }
  await form.getByLabel("Điểm đến").fill("Huế");
  await expect(form.getByText(/Đổi điểm đến sẽ bắt đầu chuyến đi mới/)).toBeVisible();
  page.once("dialog", (dialog) => dialog.dismiss());
  await form.getByRole("button", { name: "Tạo chuyến đi mới" }).click();
  await expect(page.getByRole("heading", { name: "Hà Nội" })).toBeVisible();
  expect(calls).toEqual([]);
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("next-journey.png"), fullPage: true });
});

test("same destination makes a version without resetting the session", async ({ page }) => {
  await page.clock.setFixedTime(new Date("2026-11-30T12:00:00Z"));
  await mockWorkspace(page, { withPlan: true });
  const calls: string[] = [];
  await page.route("**/api/session/reset", (route) => { calls.push("reset"); return route.fulfill({ status: 500 }); });
  await page.route("**/api/turns", (route) => {
    calls.push("turn");
    expect(route.request().postDataJSON().request).toMatchObject({ destination: "Hà Nội", start_date: plan.start_date, day_count: 2 });
    return route.fulfill({ contentType: "application/json", body: '{"accepted":true}' });
  });
  await page.goto("/");
  await openMobileTripEditor(page);
  const form = page.locator("form.departure-form");
  await expect(form.getByRole("button", { name: "Tạo phiên bản mới" })).toBeDisabled();
  await form.getByLabel("Số ngày").selectOption("2");
  await expect(form.getByRole("button", { name: "Tạo phiên bản mới" })).toBeEnabled();
  await form.getByRole("button", { name: "Tạo phiên bản mới" }).click();
  await expect.poll(() => calls).toEqual(["turn"]);
  await expect(page.getByRole("heading", { name: "Hà Nội" })).toBeVisible();
});

test("English version form hydrates from current plan", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, language: "en" });
  await page.goto("/");
  await openMobileTripEditor(page);
  const form = page.locator("form.departure-form");
  const map = page.getByRole("figure", { name: "Exploration illustration" });
  if (page.viewportSize()!.width < 640) {
    await expect(map).toHaveCount(0);
  } else {
    await expect(map).toBeVisible();
  }
  await expect(page.getByText(/Use chat to edit stops/)).toBeVisible();
  await expect(form.getByLabel("Destination")).toHaveValue("Hà Nội");
  await expect(form.getByRole("button", { name: "Start date" }).locator("#start-date-value")).toHaveText("December 1, 2026");
  await expect(form.getByRole("button", { name: "Create new version" })).toBeDisabled();
  await form.getByLabel("Days").selectOption("2");
  await expect(form.getByRole("button", { name: "Create new version" })).toBeEnabled();
});

test("date-only change offers a version without session reset", async ({ page }) => {
  await page.clock.setFixedTime(new Date("2026-11-30T12:00:00Z"));
  await mockWorkspace(page, { withPlan: true });
  const calls: string[] = [];
  await page.route("**/api/session/reset", (route) => { calls.push("reset"); return route.fulfill({ status: 500 }); });
  await page.route("**/api/turns", (route) => {
    calls.push("turn");
    expect(route.request().postDataJSON().request).toMatchObject({ destination: "Hà Nội", start_date: "2026-12-02", day_count: 1 });
    return route.fulfill({ contentType: "application/json", body: '{"accepted":true}' });
  });
  await page.goto("/");
  await openMobileTripEditor(page);
  const form = page.locator("form.departure-form");
  await form.getByRole("button", { name: "Ngày bắt đầu" }).click();
  await page.getByRole("dialog", { name: "Ngày bắt đầu" }).getByRole("button", { name: /, 2 tháng 12, 2026$/ }).click();
  await form.getByRole("button", { name: "Tạo phiên bản mới" }).click();
  await expect.poll(() => calls).toEqual(["turn"]);
});

test("past start date warns before a new itinerary request", async ({ page }) => {
  await page.clock.install({ time: new Date("2026-12-03T12:00:00Z") });
  await mockWorkspace(page);
  const calls: string[] = [];
  await page.route("**/api/turns", (route) => {
    calls.push("turn");
    expect(route.request().postDataJSON().request.start_date).toBe("2026-12-02");
    return route.fulfill({ contentType: "application/json", body: '{"accepted":true}' });
  });
  await page.goto("/");
  const form = page.locator("form.departure-form");
  await form.getByLabel("Điểm đến").fill("Huế");
  await form.getByRole("button", { name: "Ngày bắt đầu" }).click();
  await page.getByRole("dialog", { name: "Ngày bắt đầu" }).getByRole("button", { name: /, 2 tháng 12, 2026$/ }).click();
  page.once("dialog", async (dialog) => {
    expect(dialog.message()).toContain("Ngày bắt đầu đã qua");
    await dialog.dismiss();
  });
  await form.getByRole("button", { name: "Tạo lịch trình" }).click();
  expect(calls).toEqual([]);
  page.once("dialog", async (dialog) => {
    expect(dialog.message()).toContain("Ngày bắt đầu đã qua");
    await dialog.accept();
  });
  await form.getByRole("button", { name: "Tạo lịch trình" }).click();
  await expect.poll(() => calls).toEqual(["turn"]);
});

test("past date revision warns in English and cancel preserves current plan", async ({ page }) => {
  await page.clock.install({ time: new Date("2026-12-03T12:00:00Z") });
  await mockWorkspace(page, { withPlan: true, language: "en" });
  const calls: string[] = [];
  await page.route("**/api/turns", (route) => {
    calls.push("turn");
    return route.fulfill({ contentType: "application/json", body: '{"accepted":true}' });
  });
  await page.goto("/");
  await openMobileTripEditor(page);
  const form = page.locator("form.departure-form");
  await form.getByLabel("Days").selectOption("2");
  page.once("dialog", async (dialog) => {
    expect(dialog.message()).toContain("The start date has passed");
    await dialog.dismiss();
  });
  await form.getByRole("button", { name: "Create new version" }).click();
  expect(calls).toEqual([]);
  await expect(page.getByRole("heading", { name: "Hà Nội" })).toBeVisible();
  page.once("dialog", async (dialog) => {
    expect(dialog.message()).toContain("The start date has passed");
    await dialog.accept();
  });
  await form.getByRole("button", { name: "Create new version" }).click();
  await expect.poll(() => calls).toEqual(["turn"]);
});

test("past date warning precedes destination reset", async ({ page }) => {
  await page.clock.install({ time: new Date("2026-12-03T12:00:00Z") });
  await mockWorkspace(page, { withPlan: true });
  const calls: string[] = [];
  await page.route("**/api/session/reset", (route) => { calls.push("reset"); return route.fulfill({ status: 500 }); });
  await page.route("**/api/turns", (route) => { calls.push("turn"); return route.fulfill({ contentType: "application/json", body: '{"accepted":true}' }); });
  await page.goto("/");
  await openMobileTripEditor(page);
  const form = page.locator("form.departure-form");
  await form.getByLabel("Điểm đến").fill("Huế");
  page.once("dialog", async (dialog) => {
    expect(dialog.message()).toContain("Ngày bắt đầu đã qua");
    await dialog.dismiss();
  });
  await form.getByRole("button", { name: "Tạo chuyến đi mới" }).click();
  expect(calls).toEqual([]);
  await expect(page.getByRole("heading", { name: "Hà Nội" })).toBeVisible();
});

test("today does not show a past-date warning", async ({ page }) => {
  await page.clock.install({ time: new Date("2026-12-03T12:00:00Z") });
  await mockWorkspace(page);
  const dialogs: string[] = [];
  const calls: string[] = [];
  page.on("dialog", async (dialog) => { dialogs.push(dialog.message()); await dialog.dismiss(); });
  await page.route("**/api/turns", (route) => { calls.push(route.request().postDataJSON().request.start_date); return route.fulfill({ contentType: "application/json", body: '{"accepted":true}' }); });
  await page.goto("/");
  await page.getByLabel("Điểm đến").fill("Huế");
  await page.getByRole("button", { name: "Tạo lịch trình" }).click();
  await expect.poll(() => calls).toEqual(["2026-12-03"]);
  expect(dialogs).toEqual([]);
});

test("future start date does not show a past-date warning", async ({ page }) => {
  await page.clock.install({ time: new Date("2026-12-03T12:00:00Z") });
  await mockWorkspace(page);
  const dialogs: string[] = [];
  const calls: string[] = [];
  page.on("dialog", async (dialog) => { dialogs.push(dialog.message()); await dialog.dismiss(); });
  await page.route("**/api/turns", (route) => { calls.push(route.request().postDataJSON().request.start_date); return route.fulfill({ contentType: "application/json", body: '{"accepted":true}' }); });
  await page.goto("/");
  await page.getByLabel("Điểm đến").fill("Huế");
  await page.getByRole("button", { name: "Ngày bắt đầu" }).click();
  await page.getByRole("dialog", { name: "Ngày bắt đầu" }).getByRole("button", { name: /, 4 tháng 12, 2026$/ }).click();
  await page.getByRole("button", { name: "Tạo lịch trình" }).click();
  await expect.poll(() => calls).toEqual(["2026-12-04"]);
  expect(dialogs).toEqual([]);
});

test("next journey does not reset the previous plan when submission is unavailable", async ({ page }) => {
  await page.clock.setFixedTime(new Date("2026-11-30T12:00:00Z"));
  await mockWorkspace(page, { withPlan: true });
  const calls: string[] = [];
  await page.route("**/api/session/reset", (route) => {
    calls.push("reset");
    return route.fulfill({ status: 500, json: {} });
  });
  await page.route("**/api/turns", (route) => {
    calls.push("turn");
    expect(route.request().postDataJSON().replace_plan).toBe(true);
    return route.fulfill({ status: 503, json: {} });
  });
  await page.goto("/");
  await openMobileTripEditor(page);
  const form = page.locator("form.departure-form");
  await form.getByLabel("Điểm đến").fill("Huế");
  page.once("dialog", (dialog) => dialog.accept());
  await form.getByRole("button", { name: "Tạo chuyến đi mới" }).click();
  await expect.poll(() => calls).toEqual(["turn"]);
  await expect(page.getByRole("heading", { name: "Hà Nội" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Lưu tour" })).toBeVisible();
  await expect(form.getByLabel("Điểm đến")).toHaveValue("Huế");
});

test("a later itinerary request clears the previous snapshot save notice", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true });
  await page.route("**/api/saved-tours", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({
      id: "saved-current", title: "Hà Nội", destination: "Hà Nội",
      start_date: plan.start_date, day_count: 1, revision: 1,
      saved_at: "2026-11-20T08:00:00Z", plan,
    }),
  }));
  await page.route("**/api/turns", (route) => route.fulfill({
    contentType: "application/json", body: '{"accepted":true}',
  }));
  await page.goto("/");
  await page.getByRole("button", { name: "Lưu tour", exact: true }).click();
  await expect(page.getByRole("status").getByText("Đã lưu tour.", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Mở cửa sổ chat" }).click();
  await page.getByRole("textbox", { name: "Yêu cầu thay đổi lịch trình" }).fill("Đổi thời gian tham quan.");
  await page.getByRole("button", { name: "Gửi" }).click();
  await expect(page.getByRole("status").getByText("Đã lưu tour.", { exact: false })).toHaveCount(0);
});

test("one-day itinerary has no day links and renders the English singular unit", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, language: "en" });
  await page.goto("/");
  await expect(page.getByRole("navigation", { name: "Navigate itinerary by day" })).toHaveCount(0);
  await expect(page.getByText(/December 1, 2026\s*·\s*1 day/)).toBeVisible();
});

test("fourteen-day itinerary links navigate to the last day by keyboard", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, dayCount: 14 });
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Điều hướng lịch trình theo ngày" });
  await expect(nav.getByRole("link")).toHaveCount(14);
  const lastDayLink = nav.getByRole("link", { name: /^Ngày 14/ });
  await lastDayLink.focus();
  await lastDayLink.press("Enter");
  await expect(page).toHaveURL(/#itinerary-day-14$/);
  await expect(page.locator("#itinerary-day-14")).toBeInViewport();
  await expect(page.locator("#itinerary-day-14")).toHaveCSS("border-color", "rgb(134, 174, 236)");
});

test("language switch keeps the current plan and pending turn", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, pending: true });
  await page.route("**/api/session/language", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({
      language: "en", plan, pending: true, response: null,
      conversation: [{ role: "user", content: "Giữ nguyên lượt đang chạy." }],
      visuals_by_entry: { "stop-1": photo },
    }),
  }));
  await page.goto("/");
  await page.getByRole("button", { name: "Mở cửa sổ chat" }).click();
  await expect(page.getByText("Đang kiểm tra yêu cầu…")).toBeVisible();
  await page.getByRole("button", { name: "Chuyển sang tiếng Anh" }).click();
  await expect(page.getByRole("heading", { name: "Văn Miếu" })).toBeVisible();
  await expect(page.getByText("Giữ nguyên lượt đang chạy.")).toBeVisible();
  await expect(page.getByText("Checking your request…")).toBeVisible();
});

test("missing photo uses a compact fallback while source information remains", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, withPhoto: false });
  await page.goto("/");
  await expect(page.getByText("Chưa tìm được ảnh có giấy phép cho Văn Miếu.")).toBeVisible();
  await openStopSources(page);
  await expect(page.getByRole("link", { name: /Nguồn kiểm thử/ })).toBeVisible();
  await expect(page.locator("#itinerary-day-1 .aspect-\\[16\\/9\\]")).toHaveCount(0);
});

test("language and calendar controls meet the 44px touch target", async ({ page }) => {
  await mockWorkspace(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const language = page.getByRole("button", { name: "Chuyển sang tiếng Anh" });
  await expect(language).toBeVisible();
  expect((await language.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  await page.getByRole("button", { name: "Chuyển sang tiếng Việt" }).click();
  await page.getByRole("button", { name: "Ngày bắt đầu" }).click();
  const calendar = page.getByRole("dialog", { name: "Ngày bắt đầu" });
  await expect(calendar).toBeVisible();
  const controls = await calendar.getByRole("button").all();
  for (const control of controls) {
    expect((await control.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  }
  for (const control of await calendar.getByRole("combobox").all()) {
    expect((await control.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  }
  await expect(calendar.getByRole("combobox", { name: "Năm" })).toBeVisible();
});

test("calendar jumps to month and year before changing the departure date", async ({ page }) => {
  await mockWorkspace(page);
  await page.route("**/api/turns", (route) => route.fulfill({ contentType: "application/json", body: '{"accepted":true}' }));
  await page.goto("/");
  const trigger = page.getByRole("button", { name: "Ngày bắt đầu" });
  const initialLabel = await trigger.locator("#start-date-value").textContent();
  await trigger.click();
  const calendar = page.getByRole("dialog", { name: "Ngày bắt đầu" });
  const month = calendar.getByRole("combobox", { name: "Tháng" });
  const year = calendar.getByRole("combobox", { name: "Năm" });
  await month.selectOption("06");
  await year.selectOption("2032");
  await year.focus();
  await expect(year).toBeFocused();
  await expect(calendar.locator("#start-date-calendar-title")).toContainText("2032");
  await expect(month).toHaveValue("06");
  await expect(trigger.locator("#start-date-value")).toHaveText(initialLabel!);
  const day = calendar.getByRole("button", { name: /15.*2032/ });
  await expect(day).toBeVisible();
  await day.click();
  await expect(trigger.locator("#start-date-value")).toContainText("2032");
  await page.getByLabel("Điểm đến").fill("Huế");
  const request = page.waitForRequest((candidate) => candidate.url().endsWith("/api/turns") && candidate.method() === "POST");
  await page.getByRole("button", { name: "Tạo lịch trình" }).click();
  expect((await request).postDataJSON().request.start_date).toBe("2032-06-15");
});

test("calendar year selection follows month navigation", async ({ page }) => {
  await mockWorkspace(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Ngày bắt đầu" }).click();
  const calendar = page.getByRole("dialog", { name: "Ngày bắt đầu" });
  const month = calendar.getByRole("combobox", { name: "Tháng" });
  const year = calendar.getByRole("combobox", { name: "Năm" });
  await year.selectOption("2033");
  await month.selectOption("09");
  await expect(calendar.locator("#start-date-calendar-title")).toContainText("2033");
  await expect(month).toHaveValue("09");
  await calendar.getByRole("button", { name: "Tháng sau" }).click();
  await expect(month).toHaveValue("10");
  await expect(year).toHaveValue("2033");
});

test("calendar commits selected year only after choosing a day", async ({ page }) => {
  await mockWorkspace(page);
  await page.goto("/");
  const trigger = page.getByRole("button", { name: "Ngày bắt đầu" });
  await trigger.click();
  const calendar = page.getByRole("dialog", { name: "Ngày bắt đầu" });
  const year = calendar.getByRole("combobox", { name: "Năm" });
  await year.selectOption("2034");
  await expect(calendar.locator("#start-date-calendar-title")).toContainText("2034");
  await calendar.getByRole("button", { name: /15.*2034/ }).click();
  await expect(page.getByRole("button", { name: "Ngày bắt đầu" }).locator("#start-date-value")).toContainText("2034");
});

test("calendar quick controls keep keyboard access and fit localized viewports", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium", "One project checks all target widths");
  await mockWorkspace(page, { language: "en" });
  for (const width of [390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    const trigger = page.getByRole("button", { name: "Start date" });
    await trigger.click();
    const calendar = page.getByRole("dialog", { name: "Start date" });
    const month = calendar.getByRole("combobox", { name: "Month" });
    const year = calendar.getByRole("combobox", { name: "Year" });
    await month.selectOption("06");
    await year.selectOption("2032");
    await year.focus();
    await expect(year).toBeFocused();
    await expect(month).toHaveValue("06");
    const day = calendar.getByRole("button", { name: /15.*2032/ });
    await day.focus();
    await day.press("ArrowRight");
    await expect(calendar.getByRole("button", { name: /16.*2032/ })).toBeFocused();
    if (width !== 768) await page.screenshot({ path: testInfo.outputPath(`calendar-en-${width}.png`), fullPage: true });
    await page.keyboard.press("Escape");
    await expect(calendar).toHaveCount(0);
    await expect(trigger).toBeFocused();
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  }
});

test("new trip returns to setup after confirming plan reset", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true });
  await page.route("**/api/session/reset", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({ language: "vi", plan: null, pending: false, response: null, conversation: [] }),
  }));
  await page.goto("/");
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Chuyến đi mới", exact: true }).click();
  await expect(page.getByLabel("Điểm đến")).toBeVisible();
  await expect(page.getByRole("button", { name: "Tạo lịch trình" })).toBeVisible();
});

test("saved tours, profile and admin keep authenticated navigation", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, admin: true });
  let modelSettingsGets = 0;
  await page.route("**/api/admin/model-settings", (route) => {
    if (route.request().method() === "GET") modelSettingsGets += 1;
    return route.fulfill({ contentType: "application/json", body: JSON.stringify({ revision: 3, settings: modelSettings }) });
  });
  await page.goto("/?view=saved");
  await expect(page.getByRole("heading", { name: "Tour đã lưu" })).toBeVisible();
  await expect(page.getByRole("button", { name: /^Hà Nội một ngày/ })).toBeVisible();
  await page.goto("/?view=profile");
  await expect(page.getByRole("heading", { name: "Thông tin cá nhân" })).toBeVisible();
  await expect(page.locator("dd", { hasText: "traveler@example.com" })).toBeVisible();
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Quản lý người dùng" })).toBeVisible();
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByText("other@example.com")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Cấu hình mô hình runtime" })).toHaveCount(0);
  expect(modelSettingsGets).toBe(0);
  await page.goto("/admin/model-settings");
  await expect(page.getByRole("heading", { name: "Cấu hình mô hình runtime" })).toBeVisible();
  await expect(page).toHaveURL(/\/admin\/model-settings$/);
  await expect(page.getByText(/Không nhập API key, mật khẩu, URL dịch vụ hoặc bí mật/)).toBeVisible();
  await expect(page.getByLabel("Mã mô hình").nth(1)).toHaveValue("planner-model");
  expect(modelSettingsGets).toBe(1);
  await page.locator('button[aria-controls="account-panel"]').click();
  await page.getByRole("button", { name: "Cấu hình mô hình agent" }).click();
  await expect(page.getByRole("heading", { name: "Cấu hình mô hình runtime" })).toBeVisible();
});

test("non-admin cannot open the administrator view from a deep link", async ({ page }) => {
  await mockWorkspace(page, { admin: false });
  await page.goto("/admin/model-settings");
  await expect(page.getByRole("heading", { name: "Quản lý người dùng" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Cấu hình mô hình runtime" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Lập lịch tham quan" })).toBeVisible();
  await expect(page).toHaveURL(/\/$/);
});

test("admin model settings save sends CSRF and keeps secret-bearing fields absent", async ({ page }) => {
  await mockWorkspace(page, { admin: true });
  await page.route("**/api/admin/model-settings", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({ contentType: "application/json", body: JSON.stringify({ revision: 3, settings: modelSettings }) });
      return;
    }
    const request = route.request();
    expect(request.headers()["x-csrf-token"]).toBe("test-csrf");
    const payload = request.postDataJSON();
    expect(payload.planner.model).toBe("planner-tuned");
    expect(payload.planner.system_prompt).toBe("Prefer concise, source-grounded plans.");
    expect(payload.planner.temperature).toBe(0.75);
    expect(payload.planner.top_p).toBe(0.9);
    expect(JSON.stringify(payload)).not.toMatch(/api[_-]?key|password|base_url/i);
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ revision: 4, settings: payload }) });
  });
  await page.goto("/admin/model-settings");
  await page.getByLabel("Mã mô hình").nth(1).fill("planner-tuned");
  await page.getByLabel("Temperature (0–2)").nth(1).fill("0.75");
  await page.getByLabel("Top-p (0–1, không gồm 0)").nth(1).fill("0.9");
  await page.getByLabel("Chỉ dẫn bổ sung theo vai trò").nth(1).fill("Prefer concise, source-grounded plans.");
  await page.getByRole("button", { name: "Lưu cấu hình mô hình" }).click();
  await expect(page.getByRole("status").getByText("Đã lưu cấu hình. Lượt mới sẽ dùng cấu hình này.")).toBeVisible();
});

test("admin model settings loading state does not expose a premature save action", async ({ page }) => {
  await mockWorkspace(page, { admin: true });
  let finishSettingsLoad: (() => void) | undefined;
  const settingsLoad = new Promise<void>((resolve) => {
    finishSettingsLoad = resolve;
  });
  await page.route("**/api/admin/model-settings", async (route) => {
    await settingsLoad;
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ revision: 3, settings: modelSettings }) });
  });
  await page.goto("/admin/model-settings");
  await expect(page.getByRole("status").getByText("Đang tải cấu hình mô hình…")).toBeVisible();
  await expect(page.getByRole("button", { name: "Lưu cấu hình mô hình" })).toHaveCount(0);
  finishSettingsLoad?.();
  await expect(page.getByRole("button", { name: "Lưu cấu hình mô hình" })).toBeEnabled();
});

test("admin usage controls show split reservations and save with CSRF", async ({ page }) => {
  await mockWorkspace(page, { admin: true, language: "en" });
  const controls = {
    enabled: true, max_sessions_per_network: 20, max_turns_per_network: 60,
    max_turns_per_session: 3, daily_token_limit: 1000, monthly_token_limit: 5000,
    daily_tavily_limit: 10, monthly_tavily_limit: 50,
  };
  await page.route("**/api/admin/usage", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({ contentType: "application/json", body: JSON.stringify({
        revision: 1, controls, reservations: { guest_model_day_used: 4,
          authenticated_model_day_used: 7, model_day_remaining: 989,
          model_day_denied: 2, guest_model_month_used: 4,
          authenticated_model_month_used: 7, model_month_remaining: 4989,
          model_month_denied: 2, guest_tavily_day_used: 1,
          authenticated_tavily_day_used: 3, tavily_day_remaining: 6,
          tavily_day_denied: 1, guest_tavily_month_used: 1,
          authenticated_tavily_month_used: 3, tavily_month_remaining: 46,
          tavily_month_denied: 1 },
      }) });
      return;
    }
    expect(route.request().headers()["x-csrf-token"]).toBe("test-csrf");
    expect(route.request().postDataJSON().enabled).toBe(false);
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ revision: 2, controls }) });
  });
  await page.goto("/admin/usage");
  await expect(page.getByRole("heading", { name: "Usage & Limits" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Open chat" })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Guests", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Authenticated accounts" })).toBeVisible();
  await expect(page.getByText("Reserved tokens · day").first()).toBeVisible();
  for (const width of [390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(page.getByRole("heading", { name: "Usage & Limits" })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: `test-results/admin-usage-${width}.png`, fullPage: true });
  }
  await page.getByLabel("Allow guest preview").uncheck();
  await page.getByRole("button", { name: "Save limits" }).click();
  await expect(page.getByRole("status").getByText("Saved. Limits apply immediately.")).toBeVisible();
});

test("admin model settings explain missing migration and retry loading", async ({ page }) => {
  await mockWorkspace(page, { admin: true });
  let settingsGets = 0;
  await page.route("**/api/admin/model-settings", async (route) => {
    if (route.request().method() !== "GET") return route.continue();
    settingsGets += 1;
    if (settingsGets === 1) {
      await route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "Cần chạy scripts/migrate_runtime_model_settings.py trước." }) });
      return;
    }
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ revision: 3, settings: modelSettings }) });
  });
  await page.goto("/admin/model-settings");
  await expect(page.getByRole("alert").getByText(/cần migration cho cấu hình mô hình/i)).toBeVisible();
  await expect(page.getByRole("alert").getByText(/scripts\/migrate_runtime_model_settings\.py/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Lưu cấu hình mô hình" })).toHaveCount(0);
  await page.getByRole("button", { name: "Tải lại cấu hình" }).click();
  await expect(page.getByRole("button", { name: "Lưu cấu hình mô hình" })).toBeEnabled();
  expect(settingsGets).toBe(2);
});

test("admin model settings show a generic load error when the API fails for another reason", async ({ page }) => {
  await mockWorkspace(page, { admin: true });
  await page.route("**/api/admin/model-settings", (route) => route.fulfill({
    status: 500,
    contentType: "application/json",
    body: JSON.stringify({ detail: "internal error" }),
  }));
  await page.goto("/admin/model-settings");
  await expect(page.getByRole("alert").getByText("Không thể tải cấu hình mô hình.")).toBeVisible();
  await expect(page.getByRole("alert").getByText(/internal error/)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Tải lại cấu hình" })).toBeVisible();
});

test("admin model settings retain rejected draft after language switch", async ({ page }, testInfo) => {
  await mockWorkspace(page, { admin: true });
  await page.route("**/api/admin/model-settings", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({ contentType: "application/json", body: JSON.stringify({ revision: 3, settings: modelSettings }) });
      return;
    }
    await route.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"unavailable"}' });
  });
  await page.route("**/api/session/language", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({ language: "en", plan: null, pending: false, response: null, conversation: [] }),
  }));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/admin/model-settings");
  const plannerModel = page.getByLabel("Mã mô hình").nth(1);
  await plannerModel.fill("draft-model");
  await page.getByRole("button", { name: "Lưu cấu hình mô hình" }).click();
  await expect(page.getByRole("alert").getByText("Không thể lưu cấu hình mô hình. Bản nháp vẫn được giữ.")).toBeVisible();
  await expect(plannerModel).toHaveValue("draft-model");
  await page.getByRole("button", { name: "Chuyển sang tiếng Anh" }).click();
  await expect(page.getByRole("heading", { name: "Runtime model settings" })).toBeVisible();
  await expect(page.getByLabel("Model identifier").nth(1)).toHaveValue("draft-model");
  const widths = testInfo.project.name === "chromium" ? [390, 768, 1024, 1440] : [390];
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: testInfo.outputPath(`admin-settings-${width}.png`), fullPage: true });
  }
});

test("desktop header keeps chat available outside admin", async ({ page }) => {
  await mockWorkspace(page, { admin: true });
  await page.setViewportSize({ width: 1024, height: 900 });
  const headerChat = page.locator("header button[aria-controls='chat-panel']");
  await page.goto("/?view=saved");
  await expect(headerChat).toBeVisible();
  await page.goto("/?view=profile");
  await expect(headerChat).toBeVisible();
  await page.goto("/admin");
  await expect(headerChat).toBeHidden();
  await page.goto("/admin/model-settings");
  await expect(headerChat).toBeHidden();
});

test("saved snapshot remains read-only and chat retains keyboard access", async ({ page }, testInfo) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mockWorkspace(page, { withPlan: true });
  await page.route("**/api/saved-tours/saved-1", (route) => route.fulfill({
    contentType: "application/json",
    body: JSON.stringify({ id: "saved-1", title: "Hà Nội một ngày", plan, visuals_by_entry: { "stop-1": photo } }),
  }));
  const widths = testInfo.project.name === "chromium" ? [390, 768, 1024, 1440] : [390];
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/?view=saved");
    await page.getByRole("button", { name: /^Hà Nội một ngày/ }).click();
    await expect(page.getByText("Bản lưu đã xác nhận", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Lưu tour", exact: true })).toHaveCount(0);
    await openStopSources(page);
    await expect(page.getByRole("link", { name: /Nguồn kiểm thử/ })).toBeVisible();
    await expect(page.getByText(/Test creator · CC BY 4.0/)).toBeVisible();
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: testInfo.outputPath(`saved-${width}.png`), fullPage: true });
    await page.getByRole("button", { name: "Mở cửa sổ chat" }).click();
    const input = page.getByRole("textbox", { name: "Yêu cầu thay đổi lịch trình" });
    await expect(input).toBeFocused();
    await page.screenshot({ path: testInfo.outputPath(`chat-${width}.png`) });
    await input.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
  }
});

test("live and saved covers keep the date with the destination", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium", "One project checks all cover widths");
  await page.emulateMedia({ reducedMotion: "reduce" });
  const destination = "Thành phố Hồ Chí Minh và các điểm tham quan ven sông Sài Gòn";
  for (const language of ["vi", "en"] as const) {
    await mockWorkspace(page, { withPlan: true, language, destination });
    await page.route("**/api/saved-tours/saved-1", (route) => route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({ id: "saved-1", title: "Hà Nội một ngày", plan: { ...plan, destination }, visuals_by_entry: {} }),
    }));
    for (const width of [390, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      for (const saved of [false, true]) {
        await page.goto(saved ? "/?view=saved" : "/");
        if (saved) await page.getByRole("button", { name: /^Hà Nội một ngày/ }).click();
        const cover = page.locator(".journey-cover");
        const title = await cover.getByRole("heading", { name: destination }).boundingBox();
        const date = await cover.locator("time").boundingBox();
        expect(title).not.toBeNull();
        expect(date).not.toBeNull();
        expect(date!.x).toBeLessThan(title!.x + 24);
        expect(date!.y).toBeGreaterThanOrEqual(title!.y + title!.height);
        if (width === 390) {
          const launcher = await page.locator("button.fixed[aria-controls='chat-panel']").boundingBox();
          expect(launcher).not.toBeNull();
          const overlapX = Math.min(title!.x + title!.width, launcher!.x + launcher!.width) - Math.max(title!.x, launcher!.x);
          const overlapY = Math.min(title!.y + title!.height, launcher!.y + launcher!.height) - Math.max(title!.y, launcher!.y);
          expect(overlapX <= 0 || overlapY <= 0, "chat launcher must not cover destination title").toBe(true);
        }
        const save = cover.getByRole("button", { name: language === "vi" ? "Lưu tour" : "Save tour" });
        if (saved) {
          await expect(save).toHaveCount(0);
        } else {
          await expect(save).toBeVisible();
          const action = await save.boundingBox();
          const description = await cover.locator("#save-tour-description").boundingBox();
          expect(action).not.toBeNull();
          expect(description).not.toBeNull();
          expect(action!.y).toBeGreaterThanOrEqual(date!.y + date!.height);
          expect(Math.abs(action!.x - title!.x)).toBeLessThanOrEqual(2);
          expect(action!.height).toBeGreaterThanOrEqual(48);
          const rowWidth = await save.evaluate((button) => button.parentElement!.getBoundingClientRect().width);
          if (width < 640) {
            expect(Math.abs(action!.width - rowWidth)).toBeLessThanOrEqual(2);
            expect(description!.y).toBeGreaterThan(action!.y + action!.height);
          } else {
            expect(action!.width / rowWidth).toBeGreaterThanOrEqual(0.35);
            expect(action!.width / rowWidth).toBeLessThanOrEqual(0.4);
            expect(description!.x).toBeGreaterThan(action!.x + action!.width);
            expect(Math.abs(description!.y - action!.y)).toBeLessThanOrEqual(2);
          }
        }
        await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
        await page.screenshot({ path: testInfo.outputPath(`cover-${saved ? "saved" : "live"}-${language}-${width}.png`), fullPage: true });
      }
    }
  }
});

test("workspace layout fits representative widths with reduced motion", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "chromium", "One browser project captures all target widths");
  await mockWorkspace(page, { withPlan: true, admin: true, language: "en" });
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const width of [390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Văn Miếu" })).toBeVisible();
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await expect(page.locator(".rise").first()).toHaveCSS("animation-name", "none");
    if (width < 640) {
      await expect(page.locator(".revision-artwork")).toBeHidden();
    } else {
      await expect(page.locator(".revision-artwork")).toBeVisible();
    }
    if (width === 390) {
      const chat = await page.getByRole("button", { name: "Open chat" }).boundingBox();
      const save = await page.getByRole("button", { name: "Save tour", exact: true }).boundingBox();
      expect(chat).not.toBeNull();
      expect(save).not.toBeNull();
      const overlapX = Math.min(save!.x + save!.width, chat!.x + chat!.width) - Math.max(save!.x, chat!.x);
      const overlapY = Math.min(save!.y + save!.height, chat!.y + chat!.height) - Math.max(save!.y, chat!.y);
      expect(overlapX <= 0 || overlapY <= 0, "chat launcher must not cover the save action").toBe(true);
      const tip = (await page.locator(".revision-result-tip span").boundingBox())!;
      const textOverlapX = Math.min(tip.x + tip.width, chat!.x + chat!.width) - Math.max(tip.x, chat!.x);
      const textOverlapY = Math.min(tip.y + tip.height, chat!.y + chat!.height) - Math.max(tip.y, chat!.y);
      expect(textOverlapX <= 0 || textOverlapY <= 0, "chat launcher must not cover the relocated tip").toBe(true);
      await expect(page.locator("button.fixed[aria-controls='chat-panel']")).toBeVisible();
    }
    if (width === 768) {
      const save = await page.getByRole("button", { name: "Save tour", exact: true }).boundingBox();
      const chat = await page.getByRole("button", { name: "Open chat" }).boundingBox();
      expect(save).not.toBeNull();
      expect(chat).not.toBeNull();
      const overlapX = Math.min(save!.x + save!.width, chat!.x + chat!.width) - Math.max(save!.x, chat!.x);
      const overlapY = Math.min(save!.y + save!.height, chat!.y + chat!.height) - Math.max(save!.y, chat!.y);
      expect(overlapX <= 0 || overlapY <= 0, "chat launcher must not cover the save action").toBe(true);
    }
    if (width === 1024) {
      await expect(page.locator("header button[aria-controls='chat-panel']")).toBeVisible();
      await expect(page.locator("button.fixed[aria-controls='chat-panel']")).toBeHidden();
      await expect(page.getByRole("heading", { name: "Day 1" })).toBeVisible();
    }
    if (width === 1440) {
      const day = await page.getByRole("heading", { name: "Day 1" }).locator("xpath=..").boundingBox();
      const photo = await page.getByRole("img", { name: "Ảnh kiểm thử Văn Miếu" }).boundingBox();
      const place = await page.getByRole("heading", { name: "Văn Miếu" }).boundingBox();
      expect(day).not.toBeNull();
      expect(photo).not.toBeNull();
      expect(place).not.toBeNull();
      expect(day!.width).toBeGreaterThan(1000);
      expect(photo!.x).toBeGreaterThan(place!.x + place!.width);
    }
    await page.screenshot({ path: testInfo.outputPath(`workspace-${width}.png`), fullPage: true });
  }
});

test("Vietnamese create action stays clear of chat launcher at phone width", async ({ page }, testInfo) => {
  await mockWorkspace(page, { language: "vi" });
  await page.setViewportSize({ width: 390, height: 900 });
  await page.goto("/");
  const create = await page.getByRole("button", { name: "Tạo lịch trình" }).boundingBox();
  const chat = await page.getByRole("button", { name: "Mở cửa sổ chat" }).boundingBox();
  expect(create).not.toBeNull();
  expect(chat).not.toBeNull();
  const overlapX = Math.min(create!.x + create!.width, chat!.x + chat!.width) - Math.max(create!.x, chat!.x);
  const overlapY = Math.min(create!.y + create!.height, chat!.y + chat!.height) - Math.max(create!.y, chat!.y);
  expect(overlapX <= 0 || overlapY <= 0, "chat launcher must not cover the Vietnamese create action").toBe(true);
  const days = (await page.getByLabel("Số ngày").boundingBox())!;
  const dayOverlapX = Math.min(days.x + days.width, chat!.x + chat!.width) - Math.max(days.x, chat!.x);
  const dayOverlapY = Math.min(days.y + days.height, chat!.y + chat!.height) - Math.max(days.y, chat!.y);
  expect(dayOverlapX <= 0 || dayOverlapY <= 0, "chat launcher must not cover the day-count select").toBe(true);
  const destination = page.getByLabel("Điểm đến");
  const destinationBox = (await destination.boundingBox())!;
  const shift = chat!.y + 8 - destinationBox.y;
  const form = page.locator("form.departure-form");
  await form.evaluate((element, offset) => { element.style.marginTop = `${offset}px`; }, shift);
  await expect.poll(async () => {
    const field = (await destination.boundingBox())!;
    const launcher = (await page.getByRole("button", { name: "Mở cửa sổ chat" }).boundingBox())!;
    const width = Math.min(field.x + field.width, launcher.x + launcher.width) - Math.max(field.x, launcher.x);
    const height = Math.min(field.y + field.height, launcher.y + launcher.height) - Math.max(field.y, launcher.y);
    return width <= 0 || height <= 0;
  }, { message: "chat launcher must adapt when form content shifts without scrolling" }).toBe(true);
  await form.evaluate((element) => { element.style.marginTop = ""; });
  for (const { name, control } of [
    { name: "destination", control: page.getByLabel("Điểm đến") },
    { name: "start date", control: page.getByRole("button", { name: "Ngày bắt đầu" }) },
    { name: "day count", control: page.getByLabel("Số ngày") },
    { name: "create", control: page.getByRole("button", { name: "Tạo lịch trình" }) },
  ]) {
    await control.evaluate((element) => element.scrollIntoView({ block: "end" }));
    await expect.poll(async () => {
      const field = (await control.boundingBox())!;
      const launcher = (await page.getByRole("button", { name: "Mở cửa sổ chat" }).boundingBox())!;
      const width = Math.min(field.x + field.width, launcher.x + launcher.width) - Math.max(field.x, launcher.x);
      const height = Math.min(field.y + field.height, launcher.y + launcher.height) - Math.max(field.y, launcher.y);
      const browser = await page.evaluate(() => ({
        scrollY: window.scrollY,
        viewport: { width: window.innerWidth, height: window.innerHeight },
        launcherBottom: getComputedStyle(document.querySelector("button.fixed[aria-controls='chat-panel']")!).bottom,
      }));
      return { clear: width <= 0 || height <= 0, name, field, launcher, ...browser };
    }, { message: `chat launcher must not cover ${name} while scrolling` }).toMatchObject({ clear: true });
  }
  await page.screenshot({ path: testInfo.outputPath("workspace-390-vi.png"), fullPage: true });
});

test("chat launcher clears visible day navigation at phone width", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, dayCount: 14 });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const navigation = page.locator(".journey-tabs");
  const navBox = await navigation.boundingBox();
  expect(navBox).not.toBeNull();
  await page.evaluate((top) => window.scrollTo(0, top - 785), navBox!.y);

  const launcher = page.locator("button.fixed[aria-controls='chat-panel']");
  await expect(launcher).toBeVisible();
  await expect.poll(async () => {
    const chat = await launcher.boundingBox();
    const links = await navigation.locator("a").evaluateAll((items) => items
      .map((item) => item.getBoundingClientRect())
      .filter((rect) => rect.width > 0 && rect.height > 0));
    if (!chat) return false;
    return links.every((link) => {
      const overlapX = Math.min(link.right, chat.x + chat.width) - Math.max(link.left, chat.x);
      const overlapY = Math.min(link.bottom, chat.y + chat.height) - Math.max(link.top, chat.y);
      return overlapX <= 0 || overlapY <= 0;
    });
  }, { message: "chat launcher must not cover visible day links" }).toBe(true);
});

test("day headings show localized dates and stops and evidence remains touch-friendly", async ({ page }, testInfo) => {
  await mockWorkspace(page, { withPlan: true, dayCount: 2, language: "en", withPhoto: false });
  await page.goto("/");
  const first = page.locator("#itinerary-day-1");
  const second = page.locator("#itinerary-day-2");
  await expect(first.locator("time[datetime='2026-12-01']")).toHaveText("December 1, 2026");
  await expect(second.locator("time[datetime='2026-12-02']")).toHaveText("December 2, 2026");
  await expect(first.getByText("1 stop", { exact: true })).toBeVisible();
  await expect(second.getByText("0 stops", { exact: true })).toBeVisible();
  const disclosure = first.locator("details.journey-sources");
  await expect(disclosure.locator("summary")).toContainText("Sources (1)");
  await expect(disclosure).not.toHaveAttribute("open", "");
  await openStopSources(first);
  const source = disclosure.getByRole("link", { name: /Nguồn kiểm thử/ });
  await expect(source).toBeVisible();
  await expect(source).toHaveAttribute("href", plan.entries[0]!.place.source_references[0]!.url);
  expect((await source.boundingBox())?.height).toBeGreaterThanOrEqual(44);
  await expect(page.getByRole("navigation", { name: "Navigate itinerary by day" })).toHaveCSS("position", "sticky");
  await page.locator(".journey-journal").screenshot({
    path: testInfo.outputPath("itinerary-evidence.png"),
    animations: "disabled",
  });
});

test("shows a source-backed forecast only for the matching itinerary day", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, dayCount: 2 });
  await page.route("**/api/weather?*", (route) => {
    const query = new URL(route.request().url()).searchParams;
    expect(query.get("plan_id")).toBe("plan-hanoi");
    expect(query.get("revision")).toBe("1");
    return route.fulfill({ json: {
      status: "ok",
      location: "Hà Nội, Việt Nam",
      days: {
        "2026-12-01": { status: "forecast", code: 0, low_c: 17.2, high_c: 25, rain_max: 0 },
        "2026-12-02": { status: "too_far" },
      },
    } });
  });
  await page.goto("/");
  const first = page.locator("#itinerary-day-1");
  const second = page.locator("#itinerary-day-2");
  await expect(first.getByText("Trời quang")).toBeVisible();
  await expect(first.getByText("Khả năng mưa cao nhất: 0%")).toBeVisible();
  await expect(first.getByRole("link", { name: "Open-Meteo" })).toHaveAttribute("href", "https://open-meteo.com/");
  await expect(second.getByText("Chưa tới thời hạn dự báo.", { exact: false })).toBeVisible();
  await expect(second.getByText("Trời quang")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Lưu tour" })).toBeEnabled();
});

test("an unavailable forecast does not block review or saving", async ({ page }) => {
  await mockWorkspace(page, { withPlan: true, language: "en", dayCount: 2 });
  await page.route("**/api/weather?*", (route) => route.fulfill({ status: 503 }));
  await page.goto("/");
  await expect(
    page.locator("#itinerary-day-1").getByText("Forecast data is temporarily unavailable."),
  ).toBeVisible();
  await expect(
    page.locator("#itinerary-day-2").getByText("Forecast data is temporarily unavailable."),
  ).toBeVisible();
  await expect(page.getByText("Văn Miếu", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Save tour", exact: true })).toBeEnabled();
});

for (const status of ["committed", "unchanged", "provider_error", "rejected"] as const) {
  test(`planner result has readable contrast in both themes: ${status}`, async ({ page }) => {
    await mockWorkspace(page);
    await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
    const message = "Kết quả kiểm tra lịch trình tại Huế.";
    const issue = "Chi tiết kiểm tra cần đọc được.";
    let completed = false;
    await page.route("**/api/session", (route) => route.fulfill({
      json: {
        language: "vi",
        plan: completed && status === "committed" ? plan : null,
        pending: false,
        response: completed ? {
          status,
          message,
          validation_issues: [{ code: "fixture", message: issue }],
        } : null,
        visuals_by_entry: {},
        conversation: [],
      },
    }));
    await page.route("**/api/turns", (route) => {
      completed = true;
      return route.fulfill({ json: { accepted: true } });
    });

    await page.goto("/");
    await page.getByLabel("Điểm đến").fill("Huế");
    await page.getByRole("button", { name: "Tạo lịch trình" }).click();
    const result = page.getByRole("status").filter({ hasText: message });
    await expect(result.getByText(issue, { exact: true })).toBeVisible();

    for (const theme of ["dark", "light"]) {
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      const colors = await result.evaluate((element) => {
        function luminance(color: string) {
          const rgb = color.match(/[\d.]+/g)?.slice(0, 3).map(Number);
          if (!rgb || rgb.length !== 3) throw new Error(`Expected an RGB color: ${color}`);
          return rgb.map((value) => value / 255)
            .map((value) => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4)
            .reduce((sum, value, index) => sum + value * [0.2126, 0.7152, 0.0722][index], 0);
        }
        const background = luminance(getComputedStyle(element).backgroundColor);
        const ratios = [...element.querySelectorAll("p, svg")].map((child) => {
          const foreground = luminance(getComputedStyle(child).color);
          return (Math.max(foreground, background) + 0.05) / (Math.min(foreground, background) + 0.05);
        });
        return { background, ratios };
      });
      expect(colors.ratios).toHaveLength(4);
      for (const ratio of colors.ratios) expect(ratio).toBeGreaterThanOrEqual(4.5);
      if (theme === "dark") {
        expect(colors.background).toBeLessThan(0.15);
        await page.getByRole("button", { name: "Bật giao diện sáng" }).click();
      }
    }
  });
}

async function expectReadableButtonHover(button: import("@playwright/test").Locator) {
  await expect(button).toBeEnabled();
  await button.hover();
  await expect.poll(async () => button.evaluate((element) => {
    // Convert CSS colors (including OKLCH and translucent backgrounds) to sRGB.
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 1;
    const context = canvas.getContext("2d")!;
    const paint = (color: string) => {
      context.fillStyle = color;
      context.fillRect(0, 0, 1, 1);
    };
    const luminance = () => [...context.getImageData(0, 0, 1, 1).data].slice(0, 3)
      .map((channel) => channel / 255)
      .map((channel) => channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4)
      .reduce((sum, channel, index) => sum + channel * [0.2126, 0.7152, 0.0722][index]!, 0);
    const layers: string[] = [];
    for (let node: Element | null = element; node; node = node.parentElement) {
      layers.unshift(getComputedStyle(node).backgroundColor);
    }
    const foregrounds = [...new Set([element, ...element.querySelectorAll("span, svg")]
      .map((node) => getComputedStyle(node).color))];
    return Math.min(...foregrounds.map((color) => {
      paint("#fff");
      layers.forEach(paint);
      const background = luminance();
      paint(color);
      const foreground = luminance();
      return (Math.max(foreground, background) + 0.05) / (Math.min(foreground, background) + 0.05);
    }));
  }), { message: "Hovered button text and icons must remain distinguishable" }).toBeGreaterThanOrEqual(4.5);
}

test.describe("button hover contrast", () => {
  test.skip(({ isMobile }) => isMobile, "Hover requires a mouse");
  for (const theme of ["light", "dark"] as const) {
    test(`landing controls in ${theme} mode`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: theme, reducedMotion: "reduce" });
      await page.route("**/api/auth/me", (route) => route.fulfill({ json: { authenticated: false } }));
      await page.goto("/?lang=vi");
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      await expectReadableButtonHover(page.getByRole("button", { name: "Chuyển sang tiếng Anh" }));
      await expectReadableButtonHover(page.getByRole("button", { name: "Tiếp tục với Google" }));
      await expectReadableButtonHover(page.getByRole("button", { name: "Đăng nhập bằng email và mật khẩu" }));
    });

    test(`planner and account controls in ${theme} mode`, async ({ page }) => {
      await mockWorkspace(page);
      await page.emulateMedia({ colorScheme: theme, reducedMotion: "reduce" });
      await page.goto("/");
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      await page.getByLabel("Điểm đến").fill("Huế");
      await expectReadableButtonHover(page.getByRole("button", { name: "Tạo lịch trình" }));
      const account = page.locator('button[aria-controls="account-panel"]');
      await expectReadableButtonHover(account);
      await account.click();
      await expectReadableButtonHover(page.getByRole("button", { name: "Thông tin cá nhân" }));
    });

    test(`saved tour controls in ${theme} mode`, async ({ page }) => {
      await mockWorkspace(page, { withPlan: true });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: "reduce" });
      await page.goto("/?view=saved");
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      await expectReadableButtonHover(page.getByRole("button", { name: /^Hà Nội một ngày/ }));
      await expectReadableButtonHover(page.getByRole("button", { name: /^Xóa tour đã lưu:/ }));
    });
  }
});

for (const language of ["vi", "en"] as const) {
  for (const theme of ["light", "dark"] as const) {
    test(`phone prioritizes the plan and retains unfinished edits (${language}, ${theme})`, async ({ page }, testInfo) => {
      test.skip(testInfo.project.name !== "chromium", "Checks explicit phone and desktop widths once");
      await mockWorkspace(page, { withPlan: true, language });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: "reduce" });
      for (const width of [390, 1440]) {
        await page.setViewportSize({ width, height: 900 });
        await page.goto("/", { waitUntil: "domcontentloaded" });
        await expect(page.getByRole("heading", { name: "Hà Nội", exact: true })).toBeVisible();
        const form = page.locator("form.departure-form");
        const toggle = page.locator(".trip-mobile-edit");
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        if (width === 390) {
          await expect(form).toBeHidden();
          await expect(toggle).toHaveAttribute("aria-expanded", "false");
          await toggle.focus();
          await toggle.press("Enter");
          await expect(toggle).toHaveAttribute("aria-expanded", "true");
          const field = form.locator("#destination");
          await field.fill("Huế");
          await toggle.click();
          await expect(form).toBeHidden();
          await expect(toggle).toBeFocused();
          await toggle.click();
          await expect(field).toHaveValue("Huế");
        } else {
          await expect(toggle).toBeHidden();
          await expect(form).toBeVisible();
        }
        expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      }
    });
  }
}
